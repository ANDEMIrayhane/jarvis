"""Gestionnaire de profils : détection, installation confirmée, vérification.

Aucune installation n'est automatique. L'utilisateur ouvre le gestionnaire,
voit ce qui manque et confirme explicitement chaque profil. Le manifeste local
ne conserve que des choix et des dates : jamais de secret ni d'échantillon.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib
from threading import Lock
from time import monotonic
from typing import Any, Callable

from .events import EventBus

_MANIFEST_VERSION = 1
_PACKAGE_CUT = re.compile(r"[<>=!~\[]")


def _package_name(requirement: str) -> str:
    """Nom de distribution exact, tel que pip peut le désinstaller."""
    return _PACKAGE_CUT.split(requirement, 1)[0].strip().casefold()


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


@dataclass(frozen=True)
class ModuleProfile:
    key: str
    label: str
    description: str
    extra: str
    python_modules: tuple[str, ...] = ()
    commands: tuple[str, ...] = ()
    required: bool = False


PROFILES: tuple[ModuleProfile, ...] = (
    ModuleProfile("core", "Core", "Fonctions essentielles de Jarvis", "", ("tzdata",), required=True),
    ModuleProfile("desktop", "Desktop", "Fenêtre native et pont local", "desktop", ("webview",), required=True),
    ModuleProfile("audio", "Audio", "Microphone et transcription Whisper", "audio", ("sounddevice", "soundfile", "faster_whisper")),
    ModuleProfile("tts", "Voix", "Synthèse vocale Piper", "tts", ("piper",)),
    ModuleProfile("vision", "Vision", "OCR local de l'écran (opt-in)", "vision", ("mss", "PIL", "pytesseract"), ("tesseract",)),
    ModuleProfile("monitoring", "Monitoring", "État du PC et réseau local", "monitor", ("psutil",)),
    ModuleProfile("local_ai", "IA locale", "Connexion à Ollama", "llm", ("ollama",), ("ollama",)),
    ModuleProfile("online_ai", "IA en ligne", "Fournisseurs API et coffre à clés", "secrets", ("keyring",)),
    ModuleProfile("automation", "Automatisation", "Souris et clavier contrôlés", "automation", ("pyautogui",)),
    ModuleProfile("hotkey", "Raccourci", "Ctrl+Alt+J pour appeler Jarvis", "hotkey", ("keyboard",)),
)


class InstallManifest:
    """Choix et historique local des modules, écrit de façon atomique.

    Un fichier illisible ou d'une version inconnue est ignoré : on repart d'un
    manifeste vierge plutôt que d'inventer un état d'installation.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._lock = Lock()
        self._data: dict[str, Any] = self._blank()
        self._load()

    @staticmethod
    def _blank() -> dict[str, Any]:
        return {
            "version": _MANIFEST_VERSION,
            "onboarding_done": False,
            "selected": [],
            "records": {},
            "updated_at": None,
        }

    def _load(self) -> None:
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return
        if not isinstance(loaded, dict) or loaded.get("version") != _MANIFEST_VERSION:
            return
        selected = loaded.get("selected")
        records = loaded.get("records")
        updated = loaded.get("updated_at")
        self._data = {
            "version": _MANIFEST_VERSION,
            "onboarding_done": bool(loaded.get("onboarding_done", False)),
            "selected": [key for key in selected if isinstance(key, str)] if isinstance(selected, list) else [],
            "records": {
                key: [entry for entry in value if isinstance(entry, dict)][-20:]
                for key, value in records.items()
                if isinstance(key, str) and isinstance(value, list)
            }
            if isinstance(records, dict)
            else {},
            "updated_at": updated if isinstance(updated, str) else None,
        }

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.path)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            copy = json.loads(json.dumps(self._data, ensure_ascii=False))
        copy["path"] = str(self.path)
        return copy

    def mark_onboarding(self, keys: list[str]) -> None:
        with self._lock:
            self._data["onboarding_done"] = True
            self._data["selected"] = list(keys)
            self._data["updated_at"] = _now()
            self._save()

    def set_selection(self, keys: list[str]) -> None:
        """Mémorise les choix sans annoncer un premier lancement terminé."""
        with self._lock:
            self._data["selected"] = list(keys)
            self._data["updated_at"] = _now()
            self._save()

    def record(self, key: str, operation: str, outcome: dict[str, Any]) -> None:
        """Consigne une tentative réelle, réussie ou non, sans tracer de secret."""
        with self._lock:
            entry = {
                "operation": operation,
                "status": "ok" if outcome.get("ok") else "failed",
                "code": str(outcome.get("code", "")),
                "message": str(outcome.get("message", ""))[:200],
                "at": _now(),
            }
            self._data["records"].setdefault(key, []).append(entry)
            self._data["records"][key] = self._data["records"][key][-20:]
            self._data["updated_at"] = entry["at"]
            self._save()


class ModuleManager:
    def __init__(
        self,
        project_root: str | Path | None = None,
        state_file: str | Path | None = None,
        bus: EventBus | None = None,
    ) -> None:
        explicit_root = project_root is not None
        self.project_root = Path(project_root) if explicit_root else Path(__file__).resolve().parents[2]
        default_state = (
            self.project_root / "install-state.json"
            if explicit_root
            else Path(os.getenv("APPDATA", str(Path.home()))) / "Jarvis" / "install-state.json"
        )
        self.bus = bus
        self.manifest = InstallManifest(state_file or default_state)
        self._last_install: dict[str, Any] | None = None

    def _emit(self, kind: str, **payload: Any) -> None:
        if self.bus:
            self.bus.emit(kind, **payload)

    @staticmethod
    def _python_available(name: str) -> bool:
        try:
            return importlib.util.find_spec(name) is not None
        except (ImportError, ValueError):
            return False

    @staticmethod
    def _command_available(name: str) -> bool:
        return shutil.which(name) is not None

    def _run_command(
        self,
        command: list[str],
        timeout: int,
        cancel: Callable[[], bool] | None = None,
    ) -> tuple[subprocess.CompletedProcess[str], bool]:
        """Lance pip de façon annulable ; renvoie (résultat, annulé).

        Le chemin synchrone historique reste sur `subprocess.run`. Seules les
        tâches lancées par le pont utilisent cette variante, qui peut réellement
        interrompre le processus au lieu de promettre une annulation fictive.
        """
        process = subprocess.Popen(
            command,
            cwd=self.project_root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        started = monotonic()

        def stop(kill: bool) -> tuple[str, str]:
            if kill:
                process.kill()
            else:
                process.terminate()
            try:
                return process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                return process.communicate()

        try:
            while True:
                if cancel and cancel():
                    return subprocess.CompletedProcess(command, -1, *stop(False)), True
                try:
                    output, errors = process.communicate(timeout=0.2)
                    return subprocess.CompletedProcess(command, process.returncode, output, errors), False
                except subprocess.TimeoutExpired:
                    if monotonic() - started >= timeout:
                        return subprocess.CompletedProcess(command, -1, *stop(False)), False
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()

    def status(self, profile: ModuleProfile) -> dict[str, Any]:
        missing_python = [name for name in profile.python_modules if not self._python_available(name)]
        missing_commands = [name for name in profile.commands if not self._command_available(name)]
        available = not missing_python and not missing_commands
        return {
            "key": profile.key,
            "label": profile.label,
            "description": profile.description,
            "extra": profile.extra,
            "required": profile.required,
            "available": available,
            "state": "ready" if available else "missing",
            "missing_python": missing_python,
            "missing_commands": missing_commands,
        }

    def list_profiles(self) -> dict[str, Any]:
        return {
            "ok": True,
            "profiles": [self.status(profile) for profile in PROFILES],
            "python": sys.executable,
            "last_install": self._last_install,
            "manifest": self.manifest.snapshot(),
        }

    def _find(self, key: str) -> ModuleProfile:
        normalized = str(key).strip().casefold()
        for profile in PROFILES:
            if profile.key == normalized:
                return profile
        raise ValueError("Profil de module inconnu")

    def has_profile(self, key: str) -> bool:
        """Valide une clé sans lever d'exception, pour le pont."""
        return any(profile.key == str(key).strip().casefold() for profile in PROFILES)

    @classmethod
    def parse_selection(cls, selection: Any) -> list[str]:
        """Interprète la sélection envoyée par l'interface."""
        return cls._parse_keys(selection)

    @staticmethod
    def _parse_keys(selection: Any) -> list[str]:
        if isinstance(selection, str):
            try:
                selection = json.loads(selection)
            except json.JSONDecodeError:
                selection = [item.strip() for item in selection.split(",") if item.strip()]
        if not isinstance(selection, (list, tuple)):
            raise ValueError("Sélection de modules invalide")
        # Le pont valide avec `has_profile()` (insensible à la casse) : la
        # sélection doit être normalisée avant d'atteindre `_find()`.
        keys = [str(item).strip().casefold() for item in selection if str(item).strip()]
        return list(dict.fromkeys(keys))

    def verify(self, key: str) -> dict[str, Any]:
        return self.status(self._find(key))

    def install(
        self,
        key: str,
        confirmed: bool = False,
        progress: Callable[[str], None] | None = None,
        cancel: Callable[[], bool] | None = None,
    ) -> dict[str, Any]:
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
            started = f"Installation de {profile.label}…"
            self._emit("module:progress", value=key, message=started)
            if progress:
                progress(started)
            cancelled = False
            try:
                if cancel is not None:
                    completed, cancelled = self._run_command(command, 900, cancel)
                else:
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
                if cancelled:
                    result = {
                        "ok": False,
                        "code": "cancelled",
                        "message": "Installation annulée. Aucun module n'est déclaré prêt.",
                    }
                else:
                    # pip vient d'écrire dans l'environnement : sans cela,
                    # find_spec peut encore répondre « absent » dans ce processus.
                    importlib.invalidate_caches()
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
            self.manifest.record(key, "install", result)
            self._emit(
                "module:installed" if result["ok"] else "module:failed",
                value=key,
                message=result["message"],
            )
            if progress:
                progress(result["message"])
        self._last_install = result
        return result

    def _extra_packages(self, extra: str) -> set[str]:
        if not extra:
            return set()
        try:
            data = tomllib.loads((self.project_root / "pyproject.toml").read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            return set()
        extras = data.get("project", {}).get("optional-dependencies", {})
        return {_package_name(item) for item in extras.get(extra, [])}

    def _exclusive_packages(self, profile: ModuleProfile) -> set[str]:
        """Paquets appartenant uniquement à ce profil, jamais partagés."""
        mine = self._extra_packages(profile.extra)
        if not mine:
            return set()
        shared: set[str] = set()
        for other in PROFILES:
            if other.key != profile.key:
                shared |= self._extra_packages(other.extra)
        return mine - shared

    def uninstall(
        self,
        key: str,
        confirmed: bool = False,
        progress: Callable[[str], None] | None = None,
        cancel: Callable[[], bool] | None = None,
    ) -> dict[str, Any]:
        profile = self._find(key)
        if profile.required:
            return {
                "ok": False,
                "code": "required_module",
                "message": f"{profile.label} est nécessaire au fonctionnement de Jarvis.",
            }
        if not confirmed:
            return {
                "ok": False,
                "code": "confirmation_required",
                "message": f"Confirme la désinstallation du module {profile.label}.",
            }
        packages = sorted(self._exclusive_packages(profile))
        if not packages:
            return {
                "ok": False,
                "code": "nothing_to_uninstall",
                "message": "Aucun paquet n'appartient uniquement à ce profil.",
            }
        command = [sys.executable, "-m", "pip", "uninstall", "-y", *packages]
        started = f"Désinstallation de {profile.label}…"
        self._emit("module:progress", value=key, message=started)
        if progress:
            progress(started)
        cancelled = False
        try:
            if cancel is not None:
                completed, cancelled = self._run_command(command, 300, cancel)
            else:
                completed = subprocess.run(
                    command,
                    cwd=self.project_root,
                    capture_output=True,
                    text=True,
                    timeout=300,
                    check=False,
                )
        except subprocess.TimeoutExpired:
            result = {
                "ok": False,
                "code": "uninstall_timeout",
                "message": "La désinstallation a dépassé 5 minutes.",
                "command": " ".join(packages),
            }
        else:
            if cancelled:
                result = {
                    "ok": False,
                    "code": "cancelled",
                    "message": "Désinstallation annulée. Aucun paquet n'a été déclaré retiré.",
                }
            else:
                importlib.invalidate_caches()
                verification = self.status(profile)
                note = ""
                if profile.commands:
                    note = " Les programmes externes ne sont pas désinstallés."
                # pip peut renvoyer 0 sans rien retirer (autre interpréteur,
                # paquet « skipped ») : le code de sortie ne suffit pas.
                verified = completed.returncode == 0 and bool(verification["missing_python"])
                if verified:
                    code = "uninstalled"
                    message = f"Module {profile.label} désinstallé et vérifié.{note}"
                elif completed.returncode != 0:
                    code = "uninstall_failed"
                    message = "Désinstallation impossible. Consulte le journal local."
                else:
                    code = "uninstall_unverified"
                    message = "La désinstallation n'a pas pu être vérifiée : le module reste détecté."
                result = {
                    "ok": verified,
                    "code": code,
                    "message": message,
                    "packages": packages,
                    "verification": verification,
                }
        self.manifest.record(key, "uninstall", result)
        self._emit(
            "module:uninstalled" if result["ok"] else "module:failed",
            value=key,
            message=result["message"],
        )
        if progress:
            progress(result["message"])
        return result

    def complete_onboarding(
        self,
        selection: Any,
        confirmed: bool = False,
        progress: Callable[[str], None] | None = None,
        cancel: Callable[[], bool] | None = None,
    ) -> dict[str, Any]:
        """Premier lancement : mémorise les choix puis installe les profils cochés.

        Le bouton de confirmation de l'interface vaut accord explicite pour la
        sélection entière. Chaque profil est ensuite vérifié pour son propre
        compte, et son résultat est consigné dans le manifeste. Le succès global
        n'est annoncé que si **tous** les profils sont réellement prêts : un
        échec partiel reste un échec, avec la liste des modules concernés.
        """
        chosen = self._parse_keys(selection)
        for key in chosen:
            self._find(key)  # refuser toute la sélection si un profil est inconnu
        required = [profile.key for profile in PROFILES if profile.required]
        keys = list(dict.fromkeys(required + chosen))
        if not confirmed:
            return {
                "ok": False,
                "code": "confirmation_required",
                "message": "Confirme la sélection pour procéder à l'installation.",
                "selected": keys,
            }
        self.manifest.set_selection(keys)
        self._emit("module:onboarding", value="started", text=", ".join(keys))
        results: list[dict[str, Any]] = []
        for key in keys:
            outcome = self.install(
                key, True, progress=progress, cancel=cancel
            )
            results.append({"key": key, "ok": outcome["ok"], "code": outcome["code"]})
            message = f"{key} : {outcome['message']}"
            self._emit("module:progress", value=key, message=message)
            if progress:
                progress(message)
            if cancel and cancel():
                break
        ready = sum(1 for item in results if item["ok"])
        processed = {item["key"] for item in results}
        # Une annulation interrompt la boucle : les profils non traités ne
        # doivent pas être comptés comme prêts.
        failed = [item["key"] for item in results if not item["ok"]]
        failed.extend(key for key in keys if key not in processed)
        complete = not failed and len(results) == len(keys)
        if complete:
            self.manifest.mark_onboarding(keys)
        result = {
            "ok": complete,
            "code": "onboarding_done" if complete else "onboarding_partial",
            "message": (
                f"Premier lancement terminé : {ready}/{len(results)} profils prêts."
                if complete
                else f"Premier lancement incomplet : {ready}/{len(results)} profils prêts. "
                + "À installer depuis le gestionnaire : "
                + ", ".join(failed)
                + "."
            ),
            "selected": keys,
            "ready": ready,
            "failed": failed,
            "results": results,
            "manifest": self.manifest.snapshot(),
        }
        self._emit(
            "module:onboarding",
            value="done" if complete else "partial",
            ok=complete,
            message=result["message"],
        )
        return result
