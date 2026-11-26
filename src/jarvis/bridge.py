"""Pont Python ↔ JavaScript.

Toutes les méthodes renvoient une chaîne JSON valide. Aucune exception ne
remonte à l'interface : les erreurs sont structurées et sans traceback.

Deux garde-fous structurent ce pont :

* les appels sont sérialisés. L'état du pont est mutable et partagé entre le
  thread de la fenêtre et les threads audio/OCR : sans verrou, deux clics
  peuvent exécuter deux fois la même étape de mission ou écraser le callback
  de streaming ;
* les opérations à effet durable exigent un jeton émis par le pont lui-même.
  Un simple booléen venant du JavaScript n'est plus une preuve de
  confirmation : le jeton est lié à une action et à une cible précises, et
  n'est consommable qu'une fois.
"""

from __future__ import annotations

from datetime import datetime
from functools import wraps
import json
import logging
import os
from pathlib import Path
from secrets import token_urlsafe
from threading import Lock, RLock
from time import monotonic
from typing import Any, Callable

from .apps import InstalledApps
from .assistant import JarvisAssistant
from .audio import BargeInMonitor, Microphone
from .config import Settings
from .events import EventBus
from .hotkey import HotkeyManager
from .models import ModelCatalog
from .module_manager import ModuleManager
from .monitor import SystemMonitor
from .tasks import TaskRegistry
from .vision import ScreenVision

LOG = logging.getLogger("jarvis.bridge")

_CONFIRMABLE = frozenset(
    {
        "install_module",
        "uninstall_module",
        "complete_onboarding",
        "pull_model",
        "mission_next",
    }
)


class _Confirmations:
    """Registre local de jetons à usage unique, avec expiration courte."""

    MAX_TOKENS = 64

    def __init__(self, ttl: float = 300.0) -> None:
        self.ttl = float(ttl)
        self._lock = Lock()
        self._tokens: dict[str, tuple[str, float]] = {}

    def issue(self, fingerprint: str) -> str:
        token = token_urlsafe(24)
        now = monotonic()
        with self._lock:
            self._tokens = {
                key: entry for key, entry in self._tokens.items() if entry[1] > now
            }
            while len(self._tokens) >= self.MAX_TOKENS:
                self._tokens.pop(next(iter(self._tokens)))
            self._tokens[token] = (fingerprint, now + self.ttl)
        return token

    def consume(self, token: Any, fingerprint: str) -> bool:
        if not isinstance(token, str) or not token or len(token) > 128:
            return False
        with self._lock:
            entry = self._tokens.get(token)
            if entry is None:
                return False
            expected, expiry = entry
            if expected != fingerprint or expiry <= monotonic():
                return False
            del self._tokens[token]
            return True


def serialized(method: Callable[..., str]) -> Callable[..., str]:
    """Sérialise les appels du pont ; un appel bloqué répond `busy`."""

    @wraps(method)
    def wrapper(self: "DesktopApi", *args: Any, **kwargs: Any) -> str:
        if not self._lock.acquire(timeout=self._busy_timeout):
            return self._encode(
                {
                    "ok": False,
                    "code": "busy",
                    "message": "Une opération est déjà en cours. Réessaie dans un instant.",
                }
            )
        try:
            return method(self, *args, **kwargs)
        finally:
            self._lock.release()

    return wrapper


class DesktopApi:
    _busy_timeout = 5.0

    def __init__(self, settings: Settings | None = None, bus: EventBus | None = None) -> None:
        self._lock = RLock()
        self._confirmations = _Confirmations()
        self.bus = bus or EventBus()
        self.tasks = TaskRegistry(bus=self.bus)
        self.settings = settings or Settings.from_env()
        self.assistant = JarvisAssistant(self.settings, bus=self.bus)
        self.monitor = SystemMonitor()
        self.vision = ScreenVision(bus=self.bus)
        self.microphone = Microphone(bus=self.bus)
        self.microphone.vad = self.assistant.memory.get_preference("vad", "on") != "off"
        self.apps = InstalledApps()
        self.modules = ModuleManager(bus=self.bus)
        self.hotkey = HotkeyManager(bus=self.bus)
        self.barge_in = BargeInMonitor(bus=self.bus)
        voices_dir = os.getenv("JARVIS_PIPER_MODELS_DIR", "")
        if not voices_dir and self.settings.piper_model:
            voices_dir = str(Path(self.settings.piper_model).parent)
        self.models = ModelCatalog(
            self.settings.base_url,
            models_dir=voices_dir or None,
            online=self.settings.online,
        )

    @staticmethod
    def _encode(payload: Any) -> str:
        return json.dumps(payload, ensure_ascii=False)

    def _call(self, operation: Callable[[], Any]) -> str:
        try:
            return self._encode(operation())
        except Exception as exc:  # ne jamais exposer de traceback dans l'UI
            LOG.error("Erreur de pont : %s", type(exc).__name__)
            return self._encode(
                {
                    "ok": False,
                    "code": "internal_error",
                    "message": "Une erreur interne est survenue. L'interface reste utilisable.",
                }
            )

    @staticmethod
    def _fingerprint(action: str, target: str) -> str:
        return f"{action}|{target}"

    def _target(self, action: str, value: Any) -> str | None:
        """Normalise et valide la cible d'une confirmation."""
        raw = str(value or "").strip()
        if action in {"install_module", "uninstall_module"}:
            key = raw.casefold()
            return key if self.modules.has_profile(key) else None
        if action == "complete_onboarding":
            try:
                keys = self.modules.parse_selection(raw)
            except ValueError:
                return None
            if not keys or not all(self.modules.has_profile(key) for key in keys):
                return None
            return ",".join(sorted(keys))
        if action == "pull_model":
            return raw if ModelCatalog.is_valid(raw) else None
        if action == "mission_next":
            return ""
        return None

    def _confirm(
        self, action: str, target: str, candidate: Any
    ) -> tuple[bool, dict[str, Any] | None]:
        if self._confirmations.consume(candidate, self._fingerprint(action, target)):
            return True, None
        return False, {
            "ok": False,
            "code": "confirmation_required",
            "message": "Confirmation absente, expirée ou déjà utilisée. Recommence depuis le bouton.",
        }

    def _start_task(
        self,
        kind: str,
        target: str,
        work: Callable[[Any], dict[str, Any]],
        message: str,
    ) -> dict[str, Any]:
        """Lance une opération longue sans retenir le verrou du pont."""
        if self.tasks.has_running():
            return {
                "ok": False,
                "code": "task_busy",
                "message": "Une opération est déjà en cours. Attends sa fin avant d'en lancer une autre.",
            }
        task = self.tasks.start(kind, target, work)
        return {
            "ok": True,
            "code": "task_started",
            "task_id": task["id"],
            "task": task,
            "message": message,
        }

    @serialized
    def get_tasks(self) -> str:
        """État des opérations longues : aucune valeur n'est inventée ici."""
        return self._call(lambda: self.tasks.snapshot())

    @serialized
    def cancel_task(self, task_id: str = "") -> str:
        return self._call(lambda: self.tasks.cancel(str(task_id or "")))

    def wait_task(self, task_id: str = "", timeout: float = 30.0) -> str:
        """Attend une tâche ; lecteur non sérialisé, pour les tests et le diagnostic."""
        def operation() -> dict[str, Any]:
            task = self.tasks.wait(str(task_id or ""), float(timeout))
            if task is None:
                return {
                    "ok": False,
                    "code": "unknown_task",
                    "message": "Tâche inconnue.",
                }
            return {"ok": task["status"] == "done", "code": task["status"], **task}

        return self._call(operation)

    @serialized
    def request_confirmation(self, action: str, target: str = "") -> str:
        """Émet un jeton lié à une action et à sa cible, valable une seule fois."""

        def operation() -> dict[str, Any]:
            name = str(action or "")
            if name not in _CONFIRMABLE:
                return {
                    "ok": False,
                    "code": "unknown_confirmation",
                    "message": "Action confirmable inconnue.",
                }
            normalized = self._target(name, target)
            if normalized is None:
                return {
                    "ok": False,
                    "code": "invalid_target",
                    "message": "Cible de confirmation invalide.",
                }
            token = self._confirmations.issue(self._fingerprint(name, normalized))
            return {
                "ok": True,
                "token": token,
                "action": name,
                "target": normalized,
                "expires_in": int(self._confirmations.ttl),
            }

        return self._call(operation)

    @serialized
    def send_message(self, text: str) -> str:
        def operation() -> dict[str, Any]:
            self.assistant.speaker.stop()
            self.barge_in.stop()
            reply = self.assistant.handle(text)
            if self.assistant.speaker.available and reply.text:
                speaker = self.assistant.speaker
                speaker.speak_async(reply.text)
                self.barge_in.watch_async(lambda: speaker.is_speaking, speaker.stop)
            return {
                "ok": True,
                "text": reply.text,
                "level": reply.level,
                "kind": reply.kind,
                "pending_action": reply.pending_action,
                "metrics": reply.metrics,
                "mission": reply.mission,
            }

        return self._call(operation)

    @serialized
    def stop_speaking(self) -> str:
        def operation() -> dict[str, Any]:
            self.assistant.speaker.stop()
            return {"ok": True}

        return self._call(operation)

    @serialized
    def listen(self) -> str:
        return self._call(self.microphone.listen)

    # Le bus est déjà thread-safe et ne touche pas à l'état du pont : ce
    # lecteur reste disponible pendant une opération longue (progression).
    def get_events(self) -> str:
        return self._call(lambda: {"ok": True, "events": self.bus.drain()})

    @serialized
    def get_dashboard(self) -> str:
        def operation() -> dict[str, Any]:
            return {
                "ok": True,
                "clock": datetime.now().astimezone().isoformat(timespec="minutes"),
                "system": self.monitor.snapshot(),
                "metrics": self.assistant.metrics.snapshot(),
                "vision": self.vision.snapshot(),
                "speech_available": self.assistant.speaker.available,
                "provider": self.assistant.providers.status(),
                "memory": self.assistant.memory.snapshot(),
                "mission": self.assistant.missions.snapshot(),
                "tools": self.assistant.tools.snapshot(),
                "history_count": self.assistant.audit.snapshot(limit=1)["count"],
                "pending_action": self.assistant.pending_action,
                "presence": "idle",
            }

        return self._call(operation)

    @serialized
    def get_actions(self) -> str:
        from .actions import CATALOG

        return self._call(lambda: {"ok": True, "actions": CATALOG})

    @serialized
    def get_installed_apps(self) -> str:
        return self._call(self.apps.list)

    @serialized
    def save_api_key(self, provider: str, api_key: str) -> str:
        def operation() -> dict[str, Any]:
            saved = self.assistant.providers.save_key(provider, api_key)
            return {
                "ok": saved,
                "message": "Clé enregistrée dans le coffre système."
                if saved
                else "Enregistrement impossible : vérifie le coffre système.",
            }

        return self._call(operation)

    @serialized
    def configure_provider(self, provider: str, model: str, online: bool) -> str:
        def operation() -> dict[str, Any]:
            self.assistant.providers.configure(provider, model, online)
            return {"ok": True, **self.assistant.providers.status()}

        return self._call(operation)

    @serialized
    def set_mode(self, online: bool) -> str:
        return self._call(
            lambda: {"ok": True, "mode": self.assistant.set_mode(bool(online))}
        )

    @serialized
    def start_vision(self) -> str:
        return self._call(self.vision.start)

    @serialized
    def stop_vision(self) -> str:
        return self._call(self.vision.stop)

    @serialized
    def get_modules(self) -> str:
        return self._call(self.modules.list_profiles)

    @serialized
    def verify_module(self, profile: str) -> str:
        return self._call(lambda: self.modules.verify(profile))

    @serialized
    def install_module(self, profile: str, confirmation: str = "") -> str:
        def operation() -> dict[str, Any]:
            key = str(profile or "").strip().casefold()
            target = self._target("install_module", key)
            if target is None:
                return {"ok": False, "code": "unknown_profile", "message": "Profil inconnu."}
            granted, error = self._confirm("install_module", target, confirmation)
            if not granted:
                return error
            return self._start_task(
                "install_module",
                target,
                lambda ctx: self.modules.install(
                    target, True, progress=ctx.progress, cancel=lambda: ctx.cancelled
                ),
                f"Installation de {target} lancée. La progression est affichée en direct.",
            )

        return self._call(operation)

    @serialized
    def uninstall_module(self, profile: str, confirmation: str = "") -> str:
        def operation() -> dict[str, Any]:
            key = str(profile or "").strip().casefold()
            target = self._target("uninstall_module", key)
            if target is None:
                return {"ok": False, "code": "unknown_profile", "message": "Profil inconnu."}
            granted, error = self._confirm("uninstall_module", target, confirmation)
            if not granted:
                return error
            return self._start_task(
                "uninstall_module",
                target,
                lambda ctx: self.modules.uninstall(
                    target, True, progress=ctx.progress, cancel=lambda: ctx.cancelled
                ),
                f"Retrait de {target} lancé. La progression est affichée en direct.",
            )

        return self._call(operation)

    @serialized
    def complete_onboarding(self, selection: Any, confirmation: str = "") -> str:
        def operation() -> dict[str, Any]:
            try:
                keys = self.modules.parse_selection(selection)
            except ValueError:
                return {
                    "ok": False,
                    "code": "invalid_selection",
                    "message": "Sélection de modules invalide.",
                }
            target = self._target("complete_onboarding", ",".join(keys))
            if target is None:
                return {
                    "ok": False,
                    "code": "invalid_selection",
                    "message": "Sélection de modules invalide.",
                }
            granted, error = self._confirm("complete_onboarding", target, confirmation)
            if not granted:
                return error
            return self._start_task(
                "complete_onboarding",
                target,
                lambda ctx: self.modules.complete_onboarding(
                    keys, True, progress=ctx.progress, cancel=lambda: ctx.cancelled
                ),
                "Premier lancement lancé. Chaque module sera vérifié avant d'être annoncé prêt.",
            )

        return self._call(operation)

    @serialized
    def remember_fact(self, fact: str) -> str:
        return self._call(lambda: {"ok": self.assistant.memory.remember(fact)})

    @serialized
    def forget_fact(self, fact: str) -> str:
        return self._call(lambda: {"ok": self.assistant.memory.forget(fact)})

    # ---------- Vague 1 : audit, modèles, streaming ----------

    @serialized
    def get_history(self, limit: int = 50) -> str:
        def operation() -> dict[str, Any]:
            return self.assistant.audit.snapshot(max(1, min(int(limit), 100)))

        return self._call(operation)

    @serialized
    def get_models(self) -> str:
        def operation() -> dict[str, Any]:
            return {
                "ok": True,
                "current_model": self.assistant.providers.config.model,
                "current_voice": str(self.assistant.speaker.model_path or ""),
                "ollama": self.models.ollama_models(),
                "voices": [
                    {"name": voice.name, "path": voice.path}
                    for voice in self.models.piper_voices()
                ],
            }

        return self._call(operation)

    def _download_model(self, target: str) -> dict[str, Any]:
        outcome = self.models.pull_ollama(target, True)
        if outcome.get("ok"):
            self.assistant.audit.record("model_downloaded", target)
            self.assistant.providers.configure(
                self.assistant.providers.config.name,
                target,
                self.assistant.providers.config.online,
            )
        return outcome

    @serialized
    def pull_model(self, model: str, confirmation: str = "") -> str:
        def operation() -> dict[str, Any]:
            target = self._target("pull_model", model)
            if target is None:
                return {"ok": False, "code": "invalid_model", "message": "Nom de modèle invalide."}
            granted, error = self._confirm("pull_model", target, confirmation)
            if not granted:
                return error
            return self._start_task(
                "pull_model",
                target,
                lambda ctx: self._download_model(target),
                f"Téléchargement de {target} lancé. Le modèle ne sera annoncé prêt qu'après vérification.",
            )

        return self._call(operation)

    @serialized
    def set_model(self, model: str) -> str:
        def operation() -> dict[str, Any]:
            if not ModelCatalog.is_valid(model):
                return {"ok": False, "code": "invalid_model", "message": "Nom de modèle invalide."}
            self.assistant.providers.configure(
                self.assistant.providers.config.name,
                str(model).strip(),
                self.assistant.providers.config.online,
            )
            self.assistant.audit.record("model_selected", str(model))
            return {"ok": True, **self.assistant.providers.status()}

        return self._call(operation)

    @serialized
    def set_voice(self, path: str) -> str:
        def operation() -> dict[str, Any]:
            if not path:
                return {"ok": False, "code": "invalid_voice", "message": "Voix invalide."}
            available = self.assistant.speaker.set_voice(path)
            if not available:
                return {"ok": False, "code": "voice_missing", "message": "Modèle Piper introuvable."}
            self.assistant.audit.record("voice_selected", path)
            return {"ok": True, "voice": path, "message": "Voix locale sélectionnée."}

        return self._call(operation)

    @serialized
    def get_hotkey(self) -> str:
        return self._call(self.hotkey.snapshot)

    @serialized
    def start_hotkey(self) -> str:
        return self._call(self.hotkey.start)

    @serialized
    def stop_hotkey(self) -> str:
        return self._call(self.hotkey.stop)

    @serialized
    def set_vad(self, enabled: bool) -> str:
        def operation() -> dict[str, Any]:
            self.assistant.memory.set_preference("vad", "on" if enabled else "off")
            self.microphone.vad = bool(enabled)
            self.barge_in.stop()
            return {"ok": True, "vad": bool(enabled)}

        return self._call(operation)

    # ---------- Vague 2 : outils locaux et missions ----------

    @serialized
    def get_tools(self) -> str:
        return self._call(self.assistant.tools.snapshot)

    @serialized
    def tool_action(self, name: str, argument: str = "", extra: str = "") -> str:
        def operation() -> dict[str, Any]:
            tools = self.assistant.tools
            operation_name = str(name)
            if operation_name == "task_list":
                result = tools.task_list()
            elif operation_name == "export_calendar":
                result = tools.export_calendar()
            elif operation_name == "note":
                result = tools.note(argument)
            elif operation_name == "task_add":
                result = tools.task_add(argument)
            elif operation_name == "task_done":
                result = tools.task_done(argument)
            elif operation_name in {"reminder", "calendar", "search"}:
                pieces = str(argument).split("|", 1)
                if len(pieces) != 2:
                    return {
                        "ok": False,
                        "code": "invalid_arguments",
                        "message": "Sépare les deux champs avec « | ».",
                    }
                if operation_name == "reminder":
                    result = tools.reminder(pieces[0], pieces[1])
                elif operation_name == "calendar":
                    try:
                        minutes = int(extra or 30)
                    except (TypeError, ValueError):
                        minutes = 30
                    result = tools.calendar(pieces[0], pieces[1], minutes)
                else:
                    result = tools.search(pieces[0], pieces[1])
            else:
                return {"ok": False, "code": "unknown_tool", "message": "Outil inconnu."}
            self.assistant.audit.record("tool_" + operation_name, str(argument)[:200], ok=str(result.get("ok")))
            return result

        return self._call(operation)

    @serialized
    def tool_undo(self, token: str) -> str:
        def operation() -> dict[str, Any]:
            outcome = self.assistant.tools.undo(token)
            self.assistant.audit.record("tool_undo" if outcome.get("ok") else "tool_undo_failed", token)
            return outcome

        return self._call(operation)

    @serialized
    def get_mission(self) -> str:
        return self._call(self.assistant.missions.snapshot)

    @serialized
    def mission_next(self, confirmation: str = "") -> str:
        def operation() -> dict[str, Any]:
            granted, error = self._confirm("mission_next", "", confirmation)
            if not granted:
                return error
            return self.assistant.missions.next(True)

        return self._call(operation)

    @serialized
    def mission_undo(self) -> str:
        return self._call(self.assistant.missions.undo)

    @serialized
    def mission_cancel(self) -> str:
        return self._call(self.assistant.missions.cancel)
