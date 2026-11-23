from __future__ import annotations

from dataclasses import dataclass

from .actions import SafeActionExecutor
from .commands import CommandRegistry
from .memory import MemoryStore
from .metrics import Metrics
from .planner import TaskPlanner
from .providers import ProviderRouter
from .speech import PiperSpeaker


@dataclass(frozen=True)
class AssistantReply:
    text: str
    level: str = "info"
    pending_action: str | None = None
    kind: str = "simple"


class JarvisAssistant:
    def __init__(self, timezone: str = "Africa/Porto-Novo") -> None:
        self.commands=CommandRegistry(timezone); self.metrics=Metrics(); self.actions=SafeActionExecutor(self.metrics); self.pending_action: str | None=None
        self.speaker=PiperSpeaker(); self.memory=MemoryStore(); self.providers=ProviderRouter(); self.planner=TaskPlanner()

    def handle(self, text: str) -> AssistantReply:
        value=text.strip(); lowered=value.casefold()
        if not value: return AssistantReply("Je t’écoute.", "muted")
        if lowered.startswith("/mode "):
            mode=lowered.split(maxsplit=1)[1]
            self.providers.config=self.providers.config.__class__(self.providers.config.name,self.providers.config.model,self.providers.config.base_url,mode == "online")
            self.memory.set_preference("mode", mode)
            return AssistantReply(f"Mode {mode} activé.", "success")
        if lowered in {"/confirm", "confirmer", "oui", "confirme"} and self.pending_action:
            action=self.pending_action; self.pending_action=None; result=self.actions.execute(action); return AssistantReply(result.message, "success" if result.ok else "error")
        if lowered in {"/cancel", "annuler", "non"} and self.pending_action:
            self.pending_action=None; return AssistantReply("Action annulée.", "muted")
        shortcuts={"ouvre la calculatrice":"open_calculator","ouvre calculatrice":"open_calculator","/calculator":"open_calculator","ouvre le bloc-notes":"open_notepad","ouvre bloc-notes":"open_notepad","/notepad":"open_notepad","ouvre le navigateur":"open_browser","verrouille le pc":"lock_workstation","éteins le pc":"shutdown","eteins le pc":"shutdown"}
        if lowered in shortcuts: return self._confirm(shortcuts[lowered], self._prompt(shortcuts[lowered]))
        if lowered in {"/cancel_shutdown", "annule l'arrêt", "annule l arrêt"}:
            result=self.actions.cancel_shutdown(); return AssistantReply(result.message, "success" if result.ok else "error")
        result=self.commands.dispatch(value) if value.startswith("/") else None
        if result and result.text != "Commande inconnue. Utilise /help.": return AssistantReply(result.text)
        plan=self.planner.classify(value, self.providers.config.online)
        if plan.kind == "mission":
            steps=" → ".join(plan.steps)
            return AssistantReply(f"Mission détectée. Plan proposé : {steps}. Je demande confirmation avant toute action.", "warning", kind="mission")
        system="Tu es Jarvis, assistant personnel local, précis, bref et prudent. Ne prétends jamais avoir exécuté une action sans outil confirmé. Mode hors ligne : aucune API distante."
        answer=self.providers.ask(value, system)
        return AssistantReply(answer or "Je peux gérer les outils locaux disponibles. Aucun fournisseur IA actif.", "info" if answer else "muted")

    def _prompt(self, action: str) -> str:
        return {"open_calculator":"Veux-tu ouvrir la calculatrice ?","open_notepad":"Veux-tu ouvrir le bloc-notes ?","open_browser":"Veux-tu ouvrir le navigateur ?","lock_workstation":"Veux-tu verrouiller Windows ?","shutdown":"Confirmer l’arrêt de Windows dans 30 secondes ?"}[action]

    def _confirm(self, action: str, prompt: str) -> AssistantReply:
        self.pending_action=action; return AssistantReply(prompt+" Réponds « confirmer » ou « annuler ».", "warning", action)
