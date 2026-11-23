from __future__ import annotations

from dataclasses import dataclass
import json
import os
from urllib import request

from .actions import SafeActionExecutor
from .commands import CommandRegistry
from .metrics import Metrics
from .speech import PiperSpeaker


@dataclass(frozen=True)
class AssistantReply:
    text: str
    level: str = "info"
    pending_action: str | None = None


class JarvisAssistant:
    def __init__(self, timezone: str = "Africa/Porto-Novo") -> None:
        self.commands=CommandRegistry(timezone); self.metrics=Metrics(); self.actions=SafeActionExecutor(self.metrics); self.pending_action: str | None=None
        self.speaker=PiperSpeaker(); self.ollama_model=os.getenv("JARVIS_OLLAMA_MODEL", "qwen2.5:3b"); self.ollama_url=os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")

    def handle(self, text: str) -> AssistantReply:
        value=text.strip(); lowered=value.casefold()
        if not value: return AssistantReply("Je t’écoute.", "muted")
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
        ollama_reply=self._ask_ollama(value)
        return AssistantReply(ollama_reply or "Je peux gérer les outils locaux disponibles. Ollama n’est pas connecté.", "info" if ollama_reply else "muted")

    def _prompt(self, action: str) -> str:
        return {"open_calculator":"Veux-tu ouvrir la calculatrice ?","open_notepad":"Veux-tu ouvrir le bloc-notes ?","open_browser":"Veux-tu ouvrir le navigateur ?","lock_workstation":"Veux-tu verrouiller Windows ?","shutdown":"Confirmer l’arrêt de Windows dans 30 secondes ?"}[action]

    def _confirm(self, action: str, prompt: str) -> AssistantReply:
        self.pending_action=action; return AssistantReply(prompt+" Réponds « confirmer » ou « annuler ».", "warning", action)

    def _ask_ollama(self, text: str) -> str | None:
        if os.getenv("JARVIS_DISABLE_OLLAMA", "").lower() in {"1","true","yes"}: return None
        payload=json.dumps({"model":self.ollama_model,"messages":[{"role":"system","content":"Tu es Jarvis, assistant personnel local, précis, bref et prudent. Ne prétends jamais avoir exécuté une action sans outil confirmé."},{"role":"user","content":text}],"stream":False}).encode()
        try:
            req=request.Request(self.ollama_url,data=payload,headers={"Content-Type":"application/json"})
            with request.urlopen(req,timeout=8) as response: data=json.loads(response.read().decode())
            return ((data.get("message") or {}).get("content") or "").strip() or None
        except Exception: return None
