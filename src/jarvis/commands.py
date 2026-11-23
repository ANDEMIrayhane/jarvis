from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True)
class CommandResult:
    text: str
    requires_confirmation: bool = False
    action: str | None = None


class CommandRegistry:
    """Commandes explicites : aucun texte utilisateur n'est exécuté comme du shell."""

    def __init__(self, timezone: str = "Africa/Porto-Novo") -> None:
        try:
            self._zone = ZoneInfo(timezone)
        except ZoneInfoNotFoundError:
            self._zone = ZoneInfo("UTC")

    def dispatch(self, command: str) -> CommandResult:
        name = command.strip().split(maxsplit=1)[0].lower() if command.strip() else ""
        if name in {"/start", "/help"}:
            return CommandResult("Jarvis est prêt. Commandes : /status, /time, /cancel")
        if name == "/status":
            return CommandResult("Jarvis fonctionne. Les actions système restent désactivées dans cette version.")
        if name == "/time":
            now = datetime.now(self._zone).strftime("%Y-%m-%d %H:%M:%S %Z")
            return CommandResult(f"Heure locale : {now}")
        if name == "/shutdown":
            return CommandResult("Confirme l’arrêt de Windows avec /confirm_shutdown.", True, "shutdown")
        if name == "/cancel":
            return CommandResult("Aucune action en attente.")
        return CommandResult("Commande inconnue. Utilise /help.")
