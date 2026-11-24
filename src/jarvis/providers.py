"""Routeur de fournisseurs IA.

- Ollama reste le fournisseur par défaut, local, autorisé même hors ligne.
- Les fournisseurs distants exigent une clé ET le mode en ligne.
- Aucune clé ne transite dans les journaux ou les réponses de l'interface.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from typing import Any
from urllib import request
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse

from .config import Settings
from .credentials import CredentialStore
from .events import EventBus

SUPPORTED = ("ollama", "openrouter", "anthropic", "gemini")
_ENDPOINTS = {
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
    "anthropic": "https://api.anthropic.com/v1/messages",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
}


@dataclass(frozen=True)
class ProviderConfig:
    name: str = "ollama"
    model: str = "qwen2.5:3b"
    base_url: str = "http://127.0.0.1:11434"
    online: bool = False

    @classmethod
    def from_settings(cls, settings: Settings) -> "ProviderConfig":
        name = settings.provider if settings.provider in SUPPORTED else "ollama"
        return cls(name, settings.model, settings.base_url, settings.online)


class ProviderRouter:
    def __init__(
        self,
        settings: Settings | None = None,
        credentials: CredentialStore | None = None,
        bus: EventBus | None = None,
    ) -> None:
        self.config = ProviderConfig.from_settings(settings or Settings.from_env())
        self.credentials = credentials or CredentialStore()
        self.bus = bus

    def configure(self, name: str, model: str | None = None, online: bool | None = None) -> None:
        if name not in SUPPORTED:
            raise ValueError(f"Fournisseur inconnu : {name}")
        self.config = ProviderConfig(
            name=name,
            model=(model or self.config.model).strip() or self.config.model,
            base_url=self.config.base_url,
            online=self.config.online if online is None else bool(online),
        )

    def set_online(self, online: bool) -> None:
        self.config = ProviderConfig(
            self.config.name, self.config.model, self.config.base_url, bool(online)
        )

    def save_key(self, provider: str, api_key: str) -> bool:
        if provider not in SUPPORTED:
            return False
        return self.credentials.save(provider, api_key)

    def status(self) -> dict[str, Any]:
        return {
            "provider": self.config.name,
            "model": self.config.model,
            "online": self.config.online,
            "supported": list(SUPPORTED),
            "key_configured": bool(
                self.credentials.get(self.config.name) or os.getenv("JARVIS_API_KEY")
            ),
        }

    def ask(self, text: str, system: str) -> str | None:
        """Renvoie None si aucun fournisseur n'est joignable ou autorisé."""
        if self.config.name == "ollama":
            if os.getenv("JARVIS_DISABLE_OLLAMA", "").casefold() in {"1", "true", "yes"}:
                return None
            if not self.config.online and not self._is_loopback(self.config.base_url):
                self._warn(
                    "remote_ollama_blocked",
                    "Adresse Ollama distante bloquée : le mode hors ligne exige le localhost.",
                )
                return None
            return self._ollama(text, system)
        if not self.config.online:
            self._warn("online_ai_requirement", "Mode hors ligne : fournisseur distant désactivé.")
            return None
        key = self.credentials.get(self.config.name) or os.getenv("JARVIS_API_KEY")
        if not key:
            self._warn("api_key_missing", "Aucune clé API configurée pour ce fournisseur.")
            return None
        if self.config.name == "anthropic":
            return self._anthropic(text, system, key)
        if self.config.name == "gemini":
            return self._gemini(text, system, key)
        return self._openrouter(text, system, key)

    def _warn(self, code: str, message: str) -> None:
        if self.bus:
            self.bus.emit("provider:error", code=code, message=message)

    @staticmethod
    def _is_loopback(url: str) -> bool:
        """Vrai uniquement pour une adresse locale, y compris 127.x et ::1."""
        try:
            host = (urlparse(url).hostname or "").casefold()
        except ValueError:
            return False
        return host in {"localhost", "127.0.0.1", "::1"} or host.startswith("127.")

    @staticmethod
    def _post(url: str, payload: dict[str, Any], headers: dict[str, str] | None = None) -> dict:
        data = json.dumps(payload).encode("utf-8")
        request_headers = {"Content-Type": "application/json", **(headers or {})}
        req = request.Request(url, data=data, headers=request_headers, method="POST")
        with request.urlopen(req, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))

    def _ollama(self, text: str, system: str) -> str | None:
        url = self.config.base_url.rstrip("/") + "/api/chat"
        try:
            data = self._post(
                url,
                {
                    "model": self.config.model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": text},
                    ],
                    "stream": False,
                },
            )
        except (URLError, HTTPError, TimeoutError, OSError, ValueError):
            self._warn("ollama_unavailable", "Ollama n'est pas joignable en local.")
            return None
        content = ((data.get("message") or {}).get("content") or "").strip()
        return content or None

    def _openrouter(self, text: str, system: str, key: str) -> str | None:
        try:
            data = self._post(
                _ENDPOINTS["openrouter"],
                {
                    "model": self.config.model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": text},
                    ],
                },
                {"Authorization": f"Bearer {key}"},
            )
        except (URLError, HTTPError, TimeoutError, OSError, ValueError):
            self._warn("provider_unavailable", "Le fournisseur distant n'a pas répondu.")
            return None
        choices = data.get("choices") or [{}]
        return ((choices[0].get("message") or {}).get("content") or "").strip() or None

    def _anthropic(self, text: str, system: str, key: str) -> str | None:
        try:
            data = self._post(
                _ENDPOINTS["anthropic"],
                {
                    "model": self.config.model,
                    "max_tokens": 800,
                    "system": system,
                    "messages": [{"role": "user", "content": text}],
                },
                {"x-api-key": key, "anthropic-version": "2023-06-01"},
            )
        except (URLError, HTTPError, TimeoutError, OSError, ValueError):
            self._warn("provider_unavailable", "Le fournisseur distant n'a pas répondu.")
            return None
        content = data.get("content") or [{}]
        return (content[0].get("text") or "").strip() or None

    def _gemini(self, text: str, system: str, key: str) -> str | None:
        # La clé passe par un en-tête : elle n'apparaît ni dans l'URL ni dans les logs.
        url = _ENDPOINTS["gemini"].format(model=self.config.model)
        try:
            data = self._post(
                url,
                {
                    "systemInstruction": {"parts": [{"text": system}]},
                    "contents": [{"parts": [{"text": text}]}],
                },
                {"x-goog-api-key": key},
            )
        except (URLError, HTTPError, TimeoutError, OSError, ValueError):
            self._warn("provider_unavailable", "Le fournisseur distant n'a pas répondu.")
            return None
        candidates = data.get("candidates") or [{}]
        parts = ((candidates[0].get("content") or {}).get("parts") or [{}])
        return (parts[0].get("text") or "").strip() or None
