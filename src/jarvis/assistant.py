"""Moteur conversationnel local.

Garanties conservées :
- aucune commande shell arbitraire ;
- actions sensibles confirmées une par une ;
- aucune clé API dans la mémoire, les réponses ou les journaux ;
- fournisseurs distants bloqués en mode hors ligne.
"""

from __future__ import annotations

from dataclasses import dataclass

from .actions import CATALOG, SafeActionExecutor
from .commands import CommandRegistry
from .config import Settings
from .events import EventBus
from .memory import MemoryStore
from .metrics import Metrics
from .planner import TaskPlanner
from .providers import ProviderRouter
from .speech import PiperSpeaker

SYSTEM_PROMPT = (
    "Tu es Jarvis, assistant personnel local, précis, bref et prudent. "
    "Ne prétends jamais avoir exécuté une action sans outil confirmé. "
    "En mode hors ligne, n'appelle aucun service distant. Réponds en français."
)

SHORTCUTS: dict[str, str] = {
    "ouvre la calculatrice": "open_calculator",
    "ouvre calculatrice": "open_calculator",
    "/calculator": "open_calculator",
    "ouvre le bloc-notes": "open_notepad",
    "ouvre bloc-notes": "open_notepad",
    "/notepad": "open_notepad",
    "ouvre le navigateur": "open_browser",
    "verrouille le pc": "lock_workstation",
    "éteins le pc": "shutdown",
    "eteins le pc": "shutdown",
}

PROMPTS: dict[str, str] = {
    "open_calculator": "Veux-tu ouvrir la calculatrice ?",
    "open_notepad": "Veux-tu ouvrir le bloc-notes ?",
    "open_browser": "Veux-tu ouvrir le navigateur ?",
    "lock_workstation": "Veux-tu verrouiller Windows ?",
    "shutdown": "Confirmer l'arrêt de Windows dans 30 secondes ?",
}


@dataclass(frozen=True)
class AssistantReply:
    text: str
    level: str = "info"
    pending_action: str | None = None
    kind: str = "simple"
    metrics: dict[str, object] | None = None


class JarvisAssistant:
    def __init__(
        self,
        settings: Settings | None = None,
        bus: EventBus | None = None,
        memory: MemoryStore | None = None,
        providers: ProviderRouter | None = None,
        speaker: PiperSpeaker | None = None,
    ) -> None:
        self.settings = settings or Settings.from_env()
        self.bus = bus or EventBus()
        self.metrics = Metrics()
        self.actions = SafeActionExecutor(self.metrics)
        self.commands = CommandRegistry(self.settings.timezone)
        self.memory = memory or MemoryStore(self.settings.memory_file)
        self.providers = providers or ProviderRouter(self.settings, bus=self.bus)
        self.planner = TaskPlanner()
        self.speaker = speaker or PiperSpeaker(self.settings.piper_model, bus=self.bus)
        self.pending_action: str | None = None

    def _reply(self, text: str, level: str = "info", pending: str | None = None, kind: str = "simple") -> AssistantReply:
        return AssistantReply(
            text=text,
            level=level,
            pending_action=pending,
            kind=kind,
            metrics=self.metrics.snapshot(),
        )

    def _confirm(self, action: str) -> AssistantReply:
        self.pending_action = action
        return self._reply(
            f"{PROMPTS.get(action, 'Confirmer cette action ?')} Réponds « confirmer » ou « annuler ».",
            "warning",
            pending=action,
        )

    def handle(self, text: str) -> AssistantReply:
        value = text.strip()
        if not value:
            return self._reply("Je t'écoute.", "muted")

        lowered = value.casefold()
        command = self.commands.dispatch(value) if value.startswith("/") else None

        if command and command.intent == "mode":
            online = command.action == "online"
            self.providers.set_online(online)
            self.memory.set_preference("mode", command.action)
            return self._reply(f"Mode {command.action} activé.", "success")

        if command and command.intent == "error":
            return self._reply(command.text, "error")
        if command and command.intent in {"help", "status"}:
            return self._reply(command.text)
        if command and command.intent == "unknown":
            return self._reply(command.text, "muted")

        if lowered in {"oui", "confirmer", "confirme"} or (command and command.intent == "confirm"):
            if self.pending_action:
                action = self.pending_action
                self.pending_action = None
                outcome = self.actions.execute(action)
                return self._reply(outcome.message, "success" if outcome.ok else "error")
            return self._reply("Aucune action en attente.", "muted")

        if lowered in {"non", "annuler"} or (command and command.intent == "cancel"):
            if self.pending_action:
                self.pending_action = None
                return self._reply("Action annulée.", "muted")
            return self._reply("Aucune action en attente.", "muted")

        if lowered in SHORTCUTS:
            return self._confirm(SHORTCUTS[lowered])

        if lowered in {"/cancel_shutdown", "annule l'arrêt", "annule l arrêt"}:
            outcome = self.actions.cancel_shutdown()
            return self._reply(outcome.message, "success" if outcome.ok else "error")

        if command and command.intent == "time":
            return self._reply(command.text)

        plan = self.planner.classify(value)
        if plan.kind == "mission":
            return self._reply(
                f"Mission détectée. Plan proposé : {' → '.join(plan.steps)}. "
                "Je demande confirmation avant toute action.",
                "warning",
                kind="mission",
            )

        self.bus.emit("presence", value="think")
        try:
            answer = self.providers.ask(value, SYSTEM_PROMPT)
        finally:
            self.bus.emit("presence", value="idle")
        if answer:
            return self._reply(answer)
        return self._reply(
            "Je peux gérer les outils locaux disponibles. Aucun fournisseur IA actif.",
            "muted",
        )

    def set_mode(self, online: bool) -> str:
        mode = "online" if online else "offline"
        self.providers.set_online(online)
        self.memory.set_preference("mode", mode)
        return mode

    def snapshot(self) -> dict[str, object]:
        return {
            "pending_action": self.pending_action,
            "available_actions": list(CATALOG),
            "memory": self.memory.snapshot(),
        }
