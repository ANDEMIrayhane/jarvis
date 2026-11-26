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
        "/confirm, /cancel, /note, /tache, /tasks, /done, /rappel, /agenda, "
        "/search, /remember, /forget, /history, /mission next|undo|cancel."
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
            aliases = {
                "offline": "offline",
                "hors-ligne": "offline",
                "horsligne": "offline",
                "online": "online",
                "en-ligne": "online",
                "enligne": "online",
            }
            mode = aliases.get(argument.casefold())
            if mode is None:
                return CommandResult(
                    "Utilise /mode offline ou /mode online.", intent="error", level="error"
                )
            return CommandResult(mode, intent="mode", action=mode)
        if name in {"/confirm", "confirmer", "oui", "confirme"}:
            return CommandResult("Confirmation reçue.", intent="confirm")
        if name in {"/cancel", "annuler", "non"}:
            return CommandResult("Annulation reçue.", intent="cancel")
        if name in {"/note", "/noter"}:
            return CommandResult("Note prête.", intent="tool_note", action=argument)
        if name in {"/tache", "/tâche", "/task"}:
            return CommandResult("Tâche prête.", intent="tool_task", action=argument)
        if name in {"/tasks", "/taches", "/tâches"}:
            return CommandResult("Liste des tâches.", intent="tool_tasks")
        if name in {"/done", "/termine", "/terminé"}:
            return CommandResult("Tâche à terminer.", intent="tool_done", action=argument)
        if name in {"/rappel", "/remind"}:
            return CommandResult("Rappel prêt.", intent="tool_reminder", action=argument)
        if name in {"/agenda", "/event"}:
            return CommandResult("Événement prêt.", intent="tool_calendar", action=argument)
        if name in {"/search", "/cherche"}:
            return CommandResult("Recherche locale prête.", intent="tool_search", action=argument)
        if name in {"/remember", "/mémorise", "/memorise"}:
            return CommandResult("Fait à mémoriser.", intent="memory_remember", action=argument)
        if name in {"/forget", "/oublie"}:
            return CommandResult("Fait à oublier.", intent="memory_forget", action=argument)
        if name in {"/history", "/historique"}:
            return CommandResult("Historique local.", intent="history")
        if name == "/mission":
            operation = argument.casefold().strip() or "status"
            if operation not in {"start", "next", "undo", "cancel", "status"}:
                return CommandResult("Utilise /mission next, undo, cancel ou status.", intent="error", level="error")
            return CommandResult("Mission.", intent="mission", action=operation)
        return CommandResult("Commande inconnue. Utilise /help.", intent="unknown", level="muted")
