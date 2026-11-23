from __future__ import annotations

from dataclasses import dataclass
import json
import os
from urllib import request

from .actions import SafeActionExecutor
from .commands import CommandRegistry


@dataclass(frozen=True)
class AssistantReply:
    text: str
    level: str = "info"
    pending_action: str | None = None


class JarvisAssistant:
    def __init__(self, timezone: str = "Africa/Porto-Novo") -> None:
        self.commands = CommandRegistry(timezone)
        self.actions = SafeActionExecutor()
        self.pending_action: str | None = None
        self.ollama_model = os.getenv("JARVIS_OLLAMA_MODEL", "qwen2.5:3b")
        self.ollama_url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")

    def handle(self, text: str) -> AssistantReply:
        value = text.strip()
        if not value:
            return AssistantReply("Je t’écoute.", "muted")
        lowered = value.casefold()
        if lowered in {"/confirm", "confirmer", "oui", "confirme"} and self.pending_action:
            action = self.pending_action
            self.pending_action = None
            result = self.actions.execute(action)
            return AssistantReply(result.message, "success" if result.ok else "error")
        if lowered in {"/cancel", "annuler", "non"} and self.pending_action:
            self.pending_action = None
            return AssistantReply("Action annulée.", "muted")
        if lowered in {"ouvre la calculatrice", "ouvre calculatrice", "/calculator"}:
            return self._confirm("open_calculator", "Veux-tu ouvrir la calculatrice ?")
        if lowered in {"ouvre le bloc-notes", "ouvre bloc-notes", "/notepad"}:
            return self._confirm("open_notepad", "Veux-tu ouvrir le bloc-notes ?")
        if lowered in {"éteins le pc", "eteins le pc", "/shutdown"}:
            return self._confirm("shutdown", "Confirmer l’arrêt de Windows dans 30 secondes ?")
        if lowered in {"/cancel_shutdown", "annule l'arrêt", "annule l arrêt"}:
            result = self.actions.cancel_shutdown()
            return AssistantReply(result.message, "success" if result.ok else "error")
        result = self.commands.dispatch(value) if value.startswith("/") else None
        if result and result.text != "Commande inconnue. Utilise /help.":
            return AssistantReply(result.text)
        ollama_reply = self._ask_ollama(value)
        if ollama_reply:
            return AssistantReply(ollama_reply)
        return AssistantReply("Je peux gérer les commandes locales disponibles. Ollama n’est pas connecté.", "muted")

    def _confirm(self, action: str, prompt: str) -> AssistantReply:
        self.pending_action = action
        return AssistantReply(prompt + " Réponds « confirmer » ou « annuler ».", "warning", action)

    def _ask_ollama(self, text: str) -> str | None:
        if os.getenv("JARVIS_DISABLE_OLLAMA", "").lower() in {"1", "true", "yes"}:
            return None
        payload = json.dumps({
            "model": self.ollama_model,
            "messages": [{"role": "user", "content": text}],
            "stream": False,
        }).encode("utf-8")
        try:
            req = request.Request(self.ollama_url, data=payload, headers={"Content-Type": "application/json"})
            with request.urlopen(req, timeout=8) as response:
                data = json.loads(response.read().decode("utf-8"))
            return ((data.get("message") or {}).get("content") or "").strip() or None
        except Exception:
            return None
