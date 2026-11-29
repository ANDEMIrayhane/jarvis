"""Catalogue des modèles locaux : Ollama et voix Piper.

Aucun téléchargement n'est automatique. Le mode hors ligne refuse une base
Ollama distante. Les modèles Piper sont simplement découverts dans un dossier
local ; aucun fichier n'est envoyé.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
import re
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError

from .net import is_loopback, urlopen_allowed

_MODEL_NAME = re.compile(r"^[A-Za-z0-9._:-]{1,100}$")


@dataclass(frozen=True)
class VoiceInfo:
    name: str
    path: str


class ModelCatalog:
    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        models_dir: str | Path | None = None,
        online: bool = False,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.models_dir = Path(models_dir) if models_dir else None
        self.online = bool(online)
        self.disabled = os.getenv("JARVIS_DISABLE_OLLAMA", "").casefold() in {"1", "true", "yes"}

    @staticmethod
    def is_valid(model: str) -> bool:
        return bool(_MODEL_NAME.fullmatch(str(model or "").strip()))

    def _allowed(self) -> bool:
        if self.disabled:
            return False
        return self.online or is_loopback(self.base_url)

    def ollama_models(self) -> list[str]:
        if not self._allowed():
            return []
        try:
            with urlopen_allowed(
                self.base_url + "/api/tags", timeout=5, allow_remote=self.online
            ) as response:
                data = json.loads(response.read().decode("utf-8"))
        except (URLError, HTTPError, TimeoutError, OSError, ValueError):
            return []
        models = data.get("models") or []
        return sorted(
            {
                str(item.get("name") or item.get("model") or "").strip()
                for item in models
                if isinstance(item, dict)
            }
            - {""}
        )

    def piper_voices(self) -> list[VoiceInfo]:
        if not self.models_dir or not self.models_dir.exists():
            return []
        try:
            paths = sorted(self.models_dir.rglob("*.onnx"))
        except OSError:
            return []
        return [
            VoiceInfo(path.stem, str(path))
            for path in paths[:100]
            if not path.name.endswith(".onnx.json")
        ]

    def pull_ollama(self, model: str, confirmed: bool = False) -> dict[str, Any]:
        name = (model or "").strip()
        if not _MODEL_NAME.fullmatch(name):
            return {"ok": False, "code": "invalid_model", "message": "Nom de modèle invalide."}
        if not confirmed:
            return {
                "ok": False,
                "code": "confirmation_required",
                "message": f"Confirme le téléchargement du modèle « {name} ».",
            }
        if self.disabled:
            return {
                "ok": False,
                "code": "ollama_disabled",
                "message": "Ollama est désactivé par la configuration.",
            }
        if not self._allowed():
            return {
                "ok": False,
                "code": "remote_blocked",
                "message": "Adresse Ollama distante bloquée en mode hors ligne.",
            }
        payload = json.dumps({"name": name, "stream": False}).encode("utf-8")
        try:
            with urlopen_allowed(
                self.base_url + "/api/pull",
                data=payload,
                headers={"Content-Type": "application/json"},
                timeout=600,
                allow_remote=self.online,
            ) as response:
                raw = response.read().decode("utf-8", errors="ignore")
        except (URLError, HTTPError, TimeoutError, OSError):
            return {
                "ok": False,
                "code": "download_failed",
                "message": "Ollama n'a pas pu télécharger ce modèle. Vérifie ta connexion.",
            }
        try:
            answer = json.loads(raw) if raw.strip() else {}
        except ValueError:
            answer = {}
        if not isinstance(answer, dict) or answer.get("error"):
            return {
                "ok": False,
                "code": "download_failed",
                "message": "Ollama a signalé un échec de téléchargement. Aucun modèle n'est annoncé prêt.",
            }
        if name not in self.ollama_models():
            return {
                "ok": False,
                "code": "download_unverified",
                "message": "Le téléchargement n'a pas pu être vérifié : le modèle n'apparaît pas dans le catalogue local.",
            }
        return {
            "ok": True,
            "code": "downloaded",
            "message": f"Modèle « {name} » installé et vérifié. Il restera disponible hors ligne.",
        }
