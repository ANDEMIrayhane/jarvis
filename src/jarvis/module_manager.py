"""Gestionnaire de profils : détection, installation confirmée, vérification.

Aucune installation n'est automatique. L'utilisateur ouvre le gestionnaire,
voit ce qui manque et confirme explicitement chaque profil.
"""

from __future__ import annotations

from dataclasses import dataclass
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ModuleProfile:
    key: str
    label: str
    description: str
    extra: str
    python_modules: tuple[str, ...] = ()
    commands: tuple[str, ...] = ()


PROFILES: tuple[ModuleProfile, ...] = (
    ModuleProfile("core", "Core", "Fonctions essentielles de Jarvis", "", ("tzdata",)),
    ModuleProfile("desktop", "Desktop", "Fenêtre native et pont local", "desktop", ("webview",)),
    ModuleProfile("audio", "Audio", "Microphone et transcription Whisper", "audio", ("sounddevice", "soundfile", "faster_whisper")),
    ModuleProfile("tts", "Voix", "Synthèse vocale Piper", "tts", ("piper",)),
    ModuleProfile("vision", "Vision", "OCR local de l'écran (opt-in)", "vision", ("mss", "PIL", "pytesseract"), ("tesseract",)),
    ModuleProfile("monitoring", "Monitoring", "État du PC et réseau local", "monitor", ("psutil",)),
    ModuleProfile("local_ai", "IA locale", "Connexion à Ollama", "llm", ("ollama",), ("ollama",)),
    ModuleProfile("online_ai", "IA en ligne", "Fournisseurs API et coffre à clés", "secrets", ("keyring",)),
    ModuleProfile("automation", "Automatisation", "Souris et clavier contrôlés", "automation", ("pyautogui",)),
    ModuleProfile("hotkey", "Raccourci", "Ctrl+Alt+J pour appeler Jarvis", "hotkey", ("keyboard",)),
)


class ModuleManager:
    def __init__(self, project_root: str | Path | None = None) -> None:
        self.project_root = Path(project_root or Path(__file__).resolve().parents[2])
        self._last_install: dict[str, Any] | None = None

    @staticmethod
    def _python_available(name: str) -> bool:
        try:
            return importlib.util.find_spec(name) is not None
        except (ImportError, ValueError):
            return False

    @staticmethod
    def _command_available(name: str) -> bool:
        return shutil.which(name) is not None

    def status(self, profile: ModuleProfile) -> dict[str, Any]:
        missing_python = [name for name in profile.python_modules if not self._python_available(name)]
        missing_commands = [name for name in profile.commands if not self._command_available(name)]
        available = not missing_python and not missing_commands
        return {
            "key": profile.key,
            "label": profile.label,
            "description": profile.description,
            "extra": profile.extra,
            "available": available,
            "state": "ready" if available else "missing",
            "missing_python": missing_python,
            "missing_commands": missing_commands,
        }

    def list_profiles(self) -> dict[str, Any]:
        return {
            "profiles": [self.status(profile) for profile in PROFILES],
            "python": sys.executable,
            "last_install": self._last_install,
        }

    def _find(self, key: str) -> ModuleProfile:
        for profile in PROFILES:
            if profile.key == key:
                return profile
        raise ValueError("Profil de module inconnu")

    def verify(self, key: str) -> dict[str, Any]:
        return self.status(self._find(key))

    def install(self, key: str, confirmed: bool = False) -> dict[str, Any]:
        profile = self._find(key)
        before = self.status(profile)
        if before["available"]:
            result = {
                "ok": True,
                "code": "already_ready",
                "message": f"{profile.label} est déjà prêt.",
                "verification": before,
            }
        elif not confirmed:
            result = {
                "ok": False,
                "code": "confirmation_required",
                "message": f"Confirme l'installation du module {profile.label}.",
                "verification": before,
            }
        else:
            requirement = f".[{profile.extra}]" if profile.extra else "."
            command = [sys.executable, "-m", "pip", "install", "-e", requirement]
            try:
                completed = subprocess.run(
                    command,
                    cwd=self.project_root,
                    capture_output=True,
                    text=True,
                    timeout=900,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                result = {
                    "ok": False,
                    "code": "install_timeout",
                    "message": "L'installation a dépassé 15 minutes. Vérifie ta connexion puis réessaie.",
                    "command": requirement,
                }
            else:
                verification = self.status(profile)
                if completed.returncode == 0 and verification["available"]:
                    result = {
                        "ok": True,
                        "code": "installed",
                        "message": f"Module {profile.label} installé et vérifié.",
                        "verification": verification,
                    }
                else:
                    detail = (completed.stderr or completed.stdout or "Erreur inconnue").strip().splitlines()[-1]
                    result = {
                        "ok": False,
                        "code": "install_failed",
                        "message": f"Installation impossible : {detail[:200]}",
                        "verification": verification,
                    }
        self._last_install = result
        return result
