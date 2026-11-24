"""Commandes explicites. Aucun texte utilisateur n'est exécuté comme shell."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True)
class CommandResult:
    text: str
    intent: str = "answer"
    action: str | None = None
    level: str = "info"


class CommandRegistry:
    HELP = (
        "Jarvis est prêt. Commandes : /help, /time, /status, /mode offline|online, "
        "/confirm, /cancel."
    )

    def __init__(self, timezone: str = "Africa/Porto-Novo") -> None:
        try:
            self._zone = ZoneInfo(timezone)
        except ZoneInfoNotFoundError:
            self._zone = ZoneInfo("UTC")

    def dispatch(self, command: str) -> CommandResult:
        parts = command.strip().split(maxsplit=1)
        name = parts[0].casefold() if parts else ""
        argument = parts[1].strip() if len(parts) > 1 else ""

        if name in {"/help", "/start", "/aide"}:
            return CommandResult(self.HELP, intent="help")
        if name == "/status":
            return CommandResult(
                "Jarvis fonctionne. Les actions système restent confirmées une par une.",
                intent="status",
            )
        if name == "/time":
            now = datetime.now(self._zone).strftime("%Y-%m-%d %H:%M:%S %Z")
            return CommandResult(f"Heure locale : {now}", intent="time")
        if name == "/mode":
            if argument.casefold() not in {"offline", "online", "hors-ligne", "en-ligne"}:
                return CommandResult(
                    "Utilise /mode offline ou /mode online.", intent="error", level="error"
                )
            return CommandResult(argument, intent="mode", action=argument)
        if name in {"/confirm", "confirmer", "oui", "confirme"}:
            return CommandResult("Confirmation reçue.", intent="confirm")
        if name in {"/cancel", "annuler", "non"}:
            return CommandResult("Annulation reçue.", intent="cancel")
        return CommandResult("Commande inconnue. Utilise /help.", intent="unknown", level="muted")
