"""Pont Python ↔ JavaScript.

Toutes les méthodes renvoient une chaîne JSON valide. Aucune exception ne
remonte à l'interface : les erreurs sont structurées et sans traceback.
"""

from __future__ import annotations

from datetime import datetime
import json
import logging
import os
from pathlib import Path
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
from .vision import ScreenVision

LOG = logging.getLogger("jarvis.bridge")


class DesktopApi:
    def __init__(self, settings: Settings | None = None, bus: EventBus | None = None) -> None:
        self.bus = bus or EventBus()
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

    def stop_speaking(self) -> str:
        def operation() -> dict[str, Any]:
            self.assistant.speaker.stop()
            return {"ok": True}

        return self._call(operation)

    def listen(self) -> str:
        return self._call(self.microphone.listen)

    def get_events(self) -> str:
        return self._call(lambda: {"ok": True, "events": self.bus.drain()})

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

    def get_actions(self) -> str:
        from .actions import CATALOG

        return self._call(lambda: {"ok": True, "actions": CATALOG})

    def get_installed_apps(self) -> str:
        return self._call(self.apps.list)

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

    def configure_provider(self, provider: str, model: str, online: bool) -> str:
        def operation() -> dict[str, Any]:
            self.assistant.providers.configure(provider, model, online)
            return {"ok": True, **self.assistant.providers.status()}

        return self._call(operation)

    def set_mode(self, online: bool) -> str:
        return self._call(
            lambda: {"ok": True, "mode": self.assistant.set_mode(bool(online))}
        )

    def start_vision(self) -> str:
        return self._call(self.vision.start)

    def stop_vision(self) -> str:
        return self._call(self.vision.stop)

    def get_modules(self) -> str:
        return self._call(self.modules.list_profiles)

    def verify_module(self, profile: str) -> str:
        return self._call(lambda: self.modules.verify(profile))

    def install_module(self, profile: str, confirmed: bool = False) -> str:
        return self._call(lambda: self.modules.install(profile, bool(confirmed)))

    def uninstall_module(self, profile: str, confirmed: bool = False) -> str:
        return self._call(lambda: self.modules.uninstall(profile, bool(confirmed)))

    def complete_onboarding(self, selection: Any, confirmed: bool = False) -> str:
        """Sélection du premier lancement ; pywebview peut envoyer une liste ou un JSON."""
        return self._call(lambda: self.modules.complete_onboarding(selection, bool(confirmed)))

    def remember_fact(self, fact: str) -> str:
        return self._call(lambda: {"ok": self.assistant.memory.remember(fact)})

    def forget_fact(self, fact: str) -> str:
        return self._call(lambda: {"ok": self.assistant.memory.forget(fact)})

    # ---------- Vague 1 : audit, modèles, streaming ----------

    def get_history(self, limit: int = 50) -> str:
        def operation() -> dict[str, Any]:
            return self.assistant.audit.snapshot(max(1, min(int(limit), 100)))

        return self._call(operation)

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

    def pull_model(self, model: str, confirmed: bool = False) -> str:
        def operation() -> dict[str, Any]:
            outcome = self.models.pull_ollama(model, bool(confirmed))
            if outcome.get("ok"):
                self.assistant.audit.record("model_downloaded", str(model))
                self.assistant.providers.configure(
                    self.assistant.providers.config.name,
                    str(model),
                    self.assistant.providers.config.online,
                )
            return outcome

        return self._call(operation)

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

    def get_hotkey(self) -> str:
        return self._call(self.hotkey.snapshot)

    def start_hotkey(self) -> str:
        return self._call(self.hotkey.start)

    def stop_hotkey(self) -> str:
        return self._call(self.hotkey.stop)

    def set_vad(self, enabled: bool) -> str:
        def operation() -> dict[str, Any]:
            self.assistant.memory.set_preference("vad", "on" if enabled else "off")
            self.microphone.vad = bool(enabled)
            self.barge_in.stop()
            return {"ok": True, "vad": bool(enabled)}

        return self._call(operation)

    # ---------- Vague 2 : outils locaux et missions ----------

    def get_tools(self) -> str:
        return self._call(self.assistant.tools.snapshot)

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

    def tool_undo(self, token: str) -> str:
        def operation() -> dict[str, Any]:
            outcome = self.assistant.tools.undo(token)
            self.assistant.audit.record("tool_undo" if outcome.get("ok") else "tool_undo_failed", token)
            return outcome

        return self._call(operation)

    def get_mission(self) -> str:
        return self._call(self.assistant.missions.snapshot)

    def mission_next(self, confirmed: bool = False) -> str:
        return self._call(lambda: self.assistant.missions.next(bool(confirmed)))

    def mission_undo(self) -> str:
        return self._call(self.assistant.missions.undo)

    def mission_cancel(self) -> str:
        return self._call(self.assistant.missions.cancel)
