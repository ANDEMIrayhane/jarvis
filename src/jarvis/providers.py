from __future__ import annotations

from dataclasses import dataclass
import json
import os
from urllib import request
from urllib.error import URLError

from .credentials import CredentialStore


@dataclass(frozen=True)
class ProviderConfig:
    name: str = "ollama"
    model: str = "qwen2.5:3b"
    base_url: str = "http://127.0.0.1:11434"
    online: bool = False


class ProviderRouter:
    SUPPORTED = ("ollama", "openrouter", "anthropic", "gemini")

    def __init__(self, credentials: CredentialStore | None = None) -> None:
        self.credentials = credentials or CredentialStore()
        self.config = ProviderConfig(
            name=os.getenv("JARVIS_PROVIDER", "ollama").lower(),
            model=os.getenv("JARVIS_MODEL", os.getenv("JARVIS_OLLAMA_MODEL", "qwen2.5:3b")),
            base_url=os.getenv("JARVIS_BASE_URL", "http://127.0.0.1:11434"),
            online=os.getenv("JARVIS_ONLINE_AI", "0").lower() in {"1", "true", "yes"},
        )

    def configure(self, name: str, model: str | None = None, online: bool | None = None) -> None:
        if name not in self.SUPPORTED:
            raise ValueError(f"Fournisseur inconnu : {name}")
        self.config = ProviderConfig(name, model or self.config.model, self.config.base_url, self.config.online if online is None else online)

    def save_key(self, provider: str, key: str) -> bool:
        return self.credentials.save(provider, key)

    def status(self) -> dict[str, object]:
        return {"provider": self.config.name, "model": self.config.model, "online": self.config.online, "supported": list(self.SUPPORTED), "key_configured": bool(self.credentials.get(self.config.name) or os.getenv("JARVIS_API_KEY"))}

    def ask(self, text: str, system: str) -> str | None:
        if self.config.name == "ollama" and os.getenv("JARVIS_DISABLE_OLLAMA", "").lower() in {"1", "true", "yes"}:
            return None
        if self.config.name == "ollama":
            return self._ollama(text, system)
        if not self.config.online:
            return None
        key = self.credentials.get(self.config.name) or os.getenv("JARVIS_API_KEY")
        if not key:
            return None
        if self.config.name == "anthropic":
            return self._anthropic(text, system, key)
        if self.config.name == "gemini":
            return self._gemini(text, system, key)
        return self._openrouter(text, system, key)

    def _post(self, url: str, payload: dict, headers: dict[str, str] | None = None) -> dict:
        data=json.dumps(payload).encode("utf-8")
        req=request.Request(url, data=data, headers={"Content-Type":"application/json", **(headers or {})})
        with request.urlopen(req, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))

    def _ollama(self, text: str, system: str) -> str | None:
        try:
            data=self._post(self.config.base_url.rstrip("/")+"/api/chat", {"model":self.config.model,"messages":[{"role":"system","content":system},{"role":"user","content":text}],"stream":False})
            return ((data.get("message") or {}).get("content") or "").strip() or None
        except (URLError, TimeoutError, OSError, ValueError): return None

    def _openrouter(self, text: str, system: str, key: str) -> str | None:
        try:
            data=self._post("https://openrouter.ai/api/v1/chat/completions", {"model":self.config.model,"messages":[{"role":"system","content":system},{"role":"user","content":text}]}, {"Authorization":f"Bearer {key}","HTTP-Referer":"https://github.com/ANDEMIrayhane/jarvis"})
            return ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or None
        except (URLError, TimeoutError, OSError, ValueError): return None

    def _anthropic(self, text: str, system: str, key: str) -> str | None:
        try:
            data=self._post("https://api.anthropic.com/v1/messages", {"model":self.config.model,"max_tokens":800,"system":system,"messages":[{"role":"user","content":text}]}, {"x-api-key":key,"anthropic-version":"2023-06-01"})
            return ((data.get("content") or [{}])[0].get("text")) or None
        except (URLError, TimeoutError, OSError, ValueError): return None

    def _gemini(self, text: str, system: str, key: str) -> str | None:
        try:
            url=f"https://generativelanguage.googleapis.com/v1beta/models/{self.config.model}:generateContent?key={key}"
            data=self._post(url, {"systemInstruction":{"parts":[{"text":system}]},"contents":[{"parts":[{"text":text}]}]})
            return ((data.get("candidates") or [{}])[0].get("content") or {}).get("parts", [{}])[0].get("text")
        except (URLError, TimeoutError, OSError, ValueError): return None
