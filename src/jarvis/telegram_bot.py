from __future__ import annotations

import logging
import time
from typing import Any

import requests

from .commands import CommandRegistry
from .config import Settings

LOG = logging.getLogger("jarvis.telegram")


class TelegramBot:
    def __init__(self, settings: Settings, session: requests.Session | None = None) -> None:
        self.settings = settings
        self.http = session or requests.Session()
        self.api = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
        self.commands = CommandRegistry(settings.timezone)
        self.offset = 0

    def call(self, method: str, payload: dict[str, Any]) -> Any:
        response = self.http.post(f"{self.api}/{method}", json=payload, timeout=40)
        response.raise_for_status()
        data = response.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram API error: {data.get('description', 'unknown error')}")
        return data["result"]

    def handle_update(self, update: dict[str, Any]) -> None:
        message = update.get("message") or {}
        sender = message.get("from") or {}
        user_id = sender.get("id")
        chat_id = (message.get("chat") or {}).get("id")
        text = (message.get("text") or "").strip()
        if user_id not in self.settings.allowed_user_ids:
            LOG.warning("Message refusé pour user_id=%s", user_id)
            if chat_id is not None:
                self.call("sendMessage", {"chat_id": chat_id, "text": "Accès refusé."})
            return
        if chat_id is None or not text:
            return
        result = self.commands.dispatch(text)
        self.call("sendMessage", {"chat_id": chat_id, "text": result.text})

    def poll_forever(self) -> None:
        LOG.info("Bot Jarvis démarré en long polling")
        while True:
            try:
                updates = self.call("getUpdates", {"offset": self.offset, "timeout": 30, "allowed_updates": ["message"]})
                for update in updates:
                    self.offset = max(self.offset, int(update["update_id"]) + 1)
                    self.handle_update(update)
            except requests.RequestException:
                LOG.exception("Erreur réseau Telegram ; nouvelle tentative dans 5 secondes")
                time.sleep(5)
            except Exception:
                LOG.exception("Erreur de traitement ; nouvelle tentative dans 2 secondes")
                time.sleep(2)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = Settings.from_env()
    TelegramBot(settings).poll_forever()


if __name__ == "__main__":
    main()
