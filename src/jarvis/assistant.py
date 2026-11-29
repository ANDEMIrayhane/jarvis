"""Moteur conversationnel local.

Garanties conservées :
- aucune commande shell arbitraire ;
- actions sensibles confirmées une par une ;
- aucune clé API dans la mémoire, les réponses ou les journaux ;
- fournisseurs distants bloqués en mode hors ligne.

Les nouveaux outils locaux (notes, tâches, rappels, agenda, recherche) ne
sont jamais déclenchés par du texte libre non explicite : ils passent par une
commande `/` ou par une mission dont chaque étape est confirmée.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
import re
from time import monotonic
from typing import Callable

from .actions import CATALOG, SafeActionExecutor
from .audit import AuditLog
from .commands import CommandRegistry
from .config import Settings
from .confirmations import ConfirmationRegistry
from .events import EventBus
from .memory import MemoryStore
from .metrics import Metrics
from .missions import MissionRunner
from .planner import TaskPlanner
from .providers import ProviderRouter
from .speech import PiperSpeaker
from .tools import LocalTools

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
    "annule l'arrêt": "cancel_shutdown",
    "annule l arret": "cancel_shutdown",
    "/cancel_shutdown": "cancel_shutdown",
}

PROMPTS: dict[str, str] = {
    "open_calculator": "Veux-tu ouvrir la calculatrice ?",
    "open_notepad": "Veux-tu ouvrir le bloc-notes ?",
    "open_browser": "Veux-tu ouvrir le navigateur ?",
    "lock_workstation": "Veux-tu verrouiller Windows ?",
    "shutdown": "Confirmer l'arrêt de Windows dans 30 secondes ?",
    "cancel_shutdown": "Confirmer l'annulation de l'arrêt de Windows ?",
}

LOG = logging.getLogger("jarvis.assistant")

# Une proposition oubliée ne doit pas être confirmée plusieurs tours plus tard.
_PENDING_TTL = 120.0

_MINUTES = re.compile(r"(\d{1,3})\s*minutes?", re.IGNORECASE)
_ISO = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")


@dataclass(frozen=True)
class AssistantReply:
    text: str
    level: str = "info"
    pending_action: str | None = None
    kind: str = "simple"
    metrics: dict[str, object] | None = None
    mission: dict[str, object] | None = None
    confirmation_token: str | None = None


class JarvisAssistant:
    def __init__(
        self,
        settings: Settings | None = None,
        bus: EventBus | None = None,
        memory: MemoryStore | None = None,
        providers: ProviderRouter | None = None,
        speaker: PiperSpeaker | None = None,
        audit: AuditLog | None = None,
        tools: LocalTools | None = None,
        missions: MissionRunner | None = None,
        confirmations: ConfirmationRegistry | None = None,
        allow_text_confirmation: bool = False,
        on_mode_change: Callable[[bool], None] | None = None,
    ) -> None:
        self.settings = settings or Settings.from_env()
        self.bus = bus or EventBus()
        self.metrics = Metrics()
        self.actions = SafeActionExecutor(self.metrics)
        self.commands = CommandRegistry(self.settings.timezone)
        self.memory = memory or MemoryStore(self.settings.memory_file)
        data_dir = self.settings.memory_file.parent
        self.audit = audit or AuditLog(data_dir / "audit.jsonl")
        self.tools = tools or LocalTools(data_dir)
        self.providers = providers or ProviderRouter(self.settings, bus=self.bus)
        self.on_mode_change = on_mode_change
        # Une préférence persistée est appliquée au démarrage, quel que soit
        # le routeur fourni : sinon `/mode online`, annoncé comme persistant,
        # serait oublié au redémarrage. Le callback n'est pas appelé ici : le
        # pont n'a pas encore attaché son catalogue de modèles.
        stored = self.memory.get_preference("mode")
        if stored in {"online", "offline"}:
            self.providers.set_online(stored == "online")
        self.planner = TaskPlanner()
        self.missions = missions or MissionRunner(self.tools, self.audit, bus=self.bus)
        self.speaker = speaker or PiperSpeaker(self.settings.piper_model, bus=self.bus)
        self.pending_action: str | None = None
        self._confirmations = confirmations or ConfirmationRegistry()
        self._allow_text_confirmation = bool(allow_text_confirmation)
        self._pending_since = 0.0

    def _reply(
        self,
        text: str,
        level: str = "info",
        pending: str | None = None,
        kind: str = "simple",
        mission: dict[str, object] | None = None,
        token: str | None = None,
    ) -> AssistantReply:
        return AssistantReply(
            text=text,
            level=level,
            pending_action=pending,
            kind=kind,
            metrics=self.metrics.snapshot(),
            mission=mission,
            confirmation_token=token,
        )

    def _outcome(self, result: dict[str, object]) -> AssistantReply:
        level = "success" if result.get("ok") else "error"
        if result.get("undo"):
            self.audit.record("tool_reversible", str(result.get("message", "")), undo=str(result["undo"]))
        return self._reply(str(result.get("message", "Opération terminée.")), level)

    def _discard_pending(self) -> None:
        """Oublie la proposition en cours (tour suivant, annulation, expiration)."""
        self.pending_action = None
        self._pending_since = 0.0

    def _confirm(self, action: str) -> AssistantReply:
        if not SafeActionExecutor.known(action):
            return self._reply("Action inconnue.", "error")
        self._discard_pending()
        token = self._confirmations.issue(f"action|{action}")
        self.pending_action = action
        self._pending_since = monotonic()
        self.audit.record("action_proposed", PROMPTS.get(action, action), action=action)
        instruction = (
            "Utilise le bouton « Confirmer »."
            if not self._allow_text_confirmation
            else "Réponds « confirmer » ou « annuler »."
        )
        return self._reply(
            f"{PROMPTS.get(action, 'Confirmer cette action ?')} {instruction}",
            "warning",
            pending=action,
            token=token,
        )

    def execute_action(self, action: str) -> AssistantReply:
        """Exécute une action déjà proposée ; le jeton est vérifié par le pont."""
        if not self.pending_action or self.pending_action != action:
            return self._reply("Aucune action en attente pour cette cible.", "muted")
        self._discard_pending()
        outcome = self.actions.execute(action)
        self.audit.record(
            "action_confirmed" if outcome.ok else "action_failed", action, result=outcome.message
        )
        return self._reply(outcome.message, "success" if outcome.ok else "error")

    @staticmethod
    def _minutes(argument: str) -> str | None:
        match = _MINUTES.search(argument)
        return match.group(1) if match else None

    def _handle_tool(self, intent: str, argument: str) -> AssistantReply:
        if intent == "tool_note":
            return self._outcome(self.tools.note(argument))
        if intent == "tool_task":
            return self._outcome(self.tools.task_add(argument))
        if intent == "tool_tasks":
            tasks = self.tools.task_list().get("tasks", [])
            if not isinstance(tasks, list) or not tasks:
                return self._reply("Aucune tâche enregistrée.", "muted")
            lines = [f"{task.get('id')} — {'✓' if task.get('done') else '○'} {task.get('text')}" for task in tasks[:20]]
            return self._reply("Tâches :\n" + "\n".join(lines))
        if intent == "tool_done":
            return self._outcome(self.tools.task_done(argument))
        if intent == "tool_reminder":
            iso = _ISO.search(argument)
            minutes = self._minutes(argument)
            if not iso and not minutes:
                return self._reply("Indique un délai, par exemple : /rappel 15 minutes faire les courses.", "error")
            from datetime import datetime, timedelta

            if iso:
                due = iso.group(0)
            else:
                due = (datetime.now().astimezone() + timedelta(minutes=int(minutes or 0))).isoformat(timespec="minutes")
            text = _MINUTES.sub("", argument).strip(" :,-")
            return self._outcome(self.tools.reminder(text, due))
        if intent == "tool_calendar":
            iso = _ISO.search(argument)
            if not iso:
                return self._reply("Indique une date ISO : /agenda Vétérinaire 2026-11-25T10:30", "error")
            title = argument.replace(iso.group(0), "").strip(" :,-")
            return self._outcome(self.tools.calendar(title, iso.group(0)))
        if intent == "tool_search":
            if "|" not in argument:
                return self._reply("Syntaxe : /search C:\\Docs | rapport", "error")
            folder, query = (part.strip() for part in argument.split("|", 1))
            result = self.tools.search(folder, query)
            if not result.get("ok"):
                return self._outcome(result)
            matches = result.get("matches", [])
            if not matches:
                return self._reply("Aucun résultat local.", "muted")
            lines = [f"{item['path']}" + (f" — {item['line']}" if item.get("line") else "") for item in matches[:10]]
            return self._reply("\n".join(lines))
        return self._reply("Outil inconnu.", "error")

    def _handle_mission(self, operation: str, mission: dict[str, object] | None) -> AssistantReply:
        if operation == "start":
            snapshot = mission or self.missions.snapshot()
            return self._reply(
                f"Mission prête : {len(snapshot['steps'])} étape(s). "
                "Confirme chaque étape une par une avec « Étape suivante » ou /mission next.",
                "warning",
                kind="mission",
                mission=snapshot,
            )
        if operation == "next":
            # Le texte venant du pont JS ne prouve pas un geste humain : en
            # mode bureau, `/mission next` ne peut qu'informer, jamais exécuter.
            result = self.missions.next(self._allow_text_confirmation)
            if not self._allow_text_confirmation and result.get("code") == "confirmation_required":
                return self._reply(
                    "Confirme l'étape avec le bouton « Confirmer l'étape ».",
                    "warning",
                    kind="mission",
                    mission=result.get("mission") or self.missions.snapshot(),
                )
            snapshot = result.get("mission") or self.missions.snapshot()
            return self._reply(
                str(result.get("message", "Étape terminée.")),
                "success" if result.get("ok") else "error",
                kind="mission",
                mission=snapshot,
            )
        if operation == "undo":
            result = self.missions.undo()
            return self._reply(
                str(result.get("message", "Annulation terminée.")),
                "success" if result.get("ok") else "muted",
                kind="mission",
                mission=result.get("mission") or self.missions.snapshot(),
            )
        if operation == "cancel":
            result = self.missions.cancel()
            return self._reply(
                str(result.get("message", "Mission annulée.")),
                "muted",
                kind="mission",
                mission=result.get("mission") or self.missions.snapshot(),
            )
        snapshot = self.missions.snapshot()
        if snapshot["state"] == "idle":
            return self._reply("Aucune mission en cours.", "muted", kind="mission", mission=snapshot)
        return self._reply(
            f"Mission {snapshot['id']} : étape {snapshot['index'] + 1}/{len(snapshot['steps'])}.",
            kind="mission",
            mission=snapshot,
        )

    def handle(self, text: str) -> AssistantReply:
        value = text.strip()
        if not value:
            return self._reply("Je t'écoute.", "muted")

        lowered = value.casefold()
        command = self.commands.dispatch(value) if value.startswith("/") else None
        mission: dict[str, object] | None = None

        if self.pending_action and monotonic() - self._pending_since > _PENDING_TTL:
            self._discard_pending()
        is_confirm = lowered in {"oui", "confirmer", "confirme"} or bool(
            command and command.intent == "confirm"
        )
        is_cancel = lowered in {"non", "annuler"} or bool(command and command.intent == "cancel")
        # Une proposition non confirmée dans ce tour devient caduque : une
        # confirmation tardive ne peut plus viser une action oubliée.
        if self.pending_action and not (is_confirm or is_cancel):
            self._discard_pending()

        if command and command.intent == "mode":
            mode = self._apply_mode(command.action == "online")
            return self._reply(f"Mode {mode} activé.", "success")

        if command and command.intent == "error":
            return self._reply(command.text, "error")
        if command and command.intent in {"help", "status", "time"}:
            return self._reply(command.text)
        if command and command.intent == "unknown":
            return self._reply(command.text, "muted")
        if command and command.intent == "history":
            snapshot = self.audit.snapshot()
            return self._reply(f"{snapshot['count']} événement(s) dans l'historique local. Ouvre « Historique » pour les lire.")

        if command and command.intent in {
            "tool_note",
            "tool_task",
            "tool_tasks",
            "tool_done",
            "tool_reminder",
            "tool_calendar",
            "tool_search",
        }:
            return self._handle_tool(command.intent, command.action or "")
        if command and command.intent == "memory_remember":
            ok = self.memory.remember(command.action or "")
            self.audit.record("memory_remember" if ok else "memory_refused", command.action or "")
            return self._reply("Fait mémorisé." if ok else "Je ne peux pas mémoriser ce texte.", "success" if ok else "error")
        if command and command.intent == "memory_forget":
            ok = self.memory.forget(command.action or "")
            self.audit.record("memory_forget" if ok else "memory_forget_failed", command.action or "")
            return self._reply("Fait oublié." if ok else "Fait introuvable.", "success" if ok else "muted")
        if command and command.intent == "mission":
            return self._handle_mission(command.action or "status", mission)

        if is_confirm:
            if not self.pending_action:
                return self._reply("Aucune action en attente.", "muted")
            if not self._allow_text_confirmation:
                return self._reply(
                    "Confirme avec le bouton « Confirmer » : le texte seul ne suffit pas.",
                    "warning",
                    pending=self.pending_action,
                )
            return self.execute_action(self.pending_action)

        if is_cancel:
            if self.pending_action:
                action = self.pending_action
                self._discard_pending()
                self.audit.record("action_cancelled", action)
                return self._reply("Action annulée.", "muted")
            return self._reply("Aucune action en attente.", "muted")

        if lowered in SHORTCUTS:
            return self._confirm(SHORTCUTS[lowered])

        if lowered.startswith("note "):
            return self._outcome(self.tools.note(value[5:]))
        if lowered.startswith("ajoute une tâche ") or lowered.startswith("ajoute une tache "):
            return self._outcome(self.tools.task_add(value.split(" ", 4)[-1]))

        plan = self.planner.classify(value)
        if plan.kind == "mission":
            mission = self.missions.start(value)
            return self._reply(
                f"Mission détectée : {len(mission['steps'])} étape(s) : "
                f"{' → '.join(step['label'] for step in mission['steps'])}. "
                "Je demande confirmation avant chaque action.",
                "warning",
                kind="mission",
                mission=mission,
            )

        self.bus.emit("presence", value="think")
        self.providers.on_token = lambda piece: self.bus.emit("assistant:token", text=piece)
        provider_errors: list[str] = []
        self.providers.on_error = provider_errors.append
        answer: str | None = None
        try:
            answer = self.providers.ask(value, SYSTEM_PROMPT)
        except Exception as exc:
            # Sans initialisation, toute erreur fournisseur levait une
            # UnboundLocalError et l'UI n'apprenait jamais la fin de la réponse.
            provider_errors.append("provider_exception")
            LOG.error("Fournisseur indisponible : %s", type(exc).__name__)
            self.audit.record("provider_error", type(exc).__name__, ok=False)
            self.bus.emit(
                "provider:error",
                code="provider_exception",
                message="Le fournisseur local n'a pas répondu. Aucune réponse n'a été inventée.",
            )
        finally:
            self.providers.on_token = None
            self.providers.on_error = None
            self.bus.emit("presence", value="idle")
            self.bus.emit("assistant:done", ok=bool(answer))
        if provider_errors:
            return self._reply(
                "Le fournisseur IA n'a pas pu répondre. Aucune réponse n'a été inventée.", "error"
            )
        if answer:
            return self._reply(answer)
        return self._reply(
            "Je peux gérer les outils locaux disponibles. Aucun fournisseur IA actif.",
            "muted",
        )

    def _apply_mode(self, online: bool) -> str:
        mode = "online" if online else "offline"
        self.providers.set_online(online)
        self.memory.set_preference("mode", mode)
        self.audit.record("mode_changed", mode)
        if self.on_mode_change:
            self.on_mode_change(online)
        return mode

    def set_mode(self, online: bool) -> str:
        return self._apply_mode(online)

    def snapshot(self) -> dict[str, object]:
        return {
            "pending_action": self.pending_action,
            "available_actions": list(CATALOG),
            "memory": self.memory.snapshot(),
            "mission": self.missions.snapshot(),
        }
