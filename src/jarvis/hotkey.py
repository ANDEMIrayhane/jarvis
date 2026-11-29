"""Raccourci global optionnel Ctrl+Alt+J.

Le module `keyboard` reste une dépendance optionnelle : sans lui, Jarvis
fonctionne normalement et l'interface affiche un message clair. Le raccourci
ne fait qu'émettre un événement local, il n'exécute aucune commande.
"""

from __future__ import annotations

import importlib.util
from typing import Any, Callable

from .events import EventBus

COMBO = "ctrl+alt+j"


class HotkeyManager:
    def __init__(
        self,
        bus: EventBus | None = None,
        combo: str = COMBO,
        register: Callable[[str, Callable[[], None]], Any] | None = None,
    ) -> None:
        self.bus = bus
        self.combo = combo
        self._register = register
        self._unregister: Any | None = None
        self._module: Any | None = None
        self.active = False

    @staticmethod
    def available() -> bool:
        try:
            return importlib.util.find_spec("keyboard") is not None
        except (ImportError, ValueError):
            return False

    def _pressed(self) -> None:
        # Un enregistrement injecté peut survivre à `stop()` : la garde
        # empêche quand même tout événement après désactivation.
        if not self.active:
            return
        if self.bus:
            self.bus.emit("hotkey:pressed", value=self.combo)

    def start(self) -> dict[str, Any]:
        if self.active:
            return {"ok": True, "code": "already_active", "message": "Raccourci déjà actif."}
        if not self.available() and self._register is None:
            return {
                "ok": False,
                "code": "module_missing",
                "module": "hotkey",
                "message": "Module hotkey absent. Ouvre le gestionnaire des modules pour l'installer.",
            }
        try:
            if self._register:
                self._unregister = self._register(self.combo, self._pressed)
            else:
                if self._module is None:
                    import keyboard

                    self._module = keyboard
                self._module.add_hotkey(self.combo, self._pressed)
        except Exception:
            return {"ok": False, "code": "hotkey_failed", "message": "Impossible d'activer le raccourci."}
        self.active = True
        return {"ok": True, "message": f"Raccourci {self.combo} activé."}

    def stop(self) -> dict[str, Any]:
        if not self.active:
            return {"ok": True, "code": "already_stopped", "message": "Raccourci déjà arrêté."}
        self.active = False
        if callable(self._unregister):
            try:
                self._unregister()
            except Exception:
                pass
        self._unregister = None
        if self._module is not None:
            try:
                self._module.remove_hotkey(self.combo)
            except Exception:
                pass
        return {"ok": True, "message": "Raccourci désactivé."}

    def snapshot(self) -> dict[str, Any]:
        return {
            "ok": True,
            "combo": self.combo,
            "available": self.available() or self._register is not None,
            "active": self.active,
        }
