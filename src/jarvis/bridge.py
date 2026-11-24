"""Pont Python ↔ JavaScript.

Toutes les méthodes renvoient une chaîne JSON valide. Aucune exception ne
remonte à l'interface : les erreurs sont structurées et sans traceback.
"""

from __future__ import annotations

from datetime import datetime
import json
import logging
from typing import Any, Callable

from .apps import InstalledApps
from .assistant import JarvisAssistant
from .audio import Microphone
from .config import Settings
from .events import EventBus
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
        self.apps = InstalledApps()
        self.modules = ModuleManager()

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
            reply = self.assistant.handle(text)
            if self.assistant.speaker.available and reply.text:
                self.assistant.speaker.speak_async(reply.text)
            return {
                "ok": True,
                "text": reply.text,
                "level": reply.level,
                "kind": reply.kind,
                "pending_action": reply.pending_action,
                "metrics": reply.metrics,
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

    def remember_fact(self, fact: str) -> str:
        return self._call(lambda: {"ok": self.assistant.memory.remember(fact)})

    def forget_fact(self, fact: str) -> str:
        return self._call(lambda: {"ok": self.assistant.memory.forget(fact)})
