"""Aucun token Telegram ne doit atteindre un journal."""

from __future__ import annotations

from dataclasses import replace

import pytest
import requests

from jarvis.config import Settings
from jarvis.telegram_bot import TelegramBot


class _StopLoop(Exception):
    pass


def test_poll_errors_never_log_the_bot_token(settings, monkeypatch, caplog):
    secret = "123456:TOKEN_NE_JAMAIS_ECRIRE"
    bot = TelegramBot(replace(settings, telegram_token=secret))

    def failing_call(*args, **kwargs):
        raise requests.RequestException(f"bot{secret}/getUpdates")

    def stop(*args, **kwargs):
        raise _StopLoop()

    monkeypatch.setattr(bot, "call", failing_call)
    monkeypatch.setattr("jarvis.telegram_bot.time.sleep", stop)
    with caplog.at_level("DEBUG", logger="jarvis.telegram"):
        with pytest.raises(_StopLoop):
            bot.poll_forever()
    assert secret not in caplog.text
    assert "RequestException" in caplog.text
