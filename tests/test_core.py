import pytest

from jarvis.commands import CommandRegistry
from jarvis.config import ConfigurationError, Settings


def test_settings_requires_token(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.setenv("TELEGRAM_ALLOWED_USER_IDS", "123")
    with pytest.raises(ConfigurationError):
        Settings.from_env()


def test_settings_parses_allowlist(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "not-printed")
    monkeypatch.setenv("TELEGRAM_ALLOWED_USER_IDS", "123, 456")
    settings = Settings.from_env()
    assert settings.allowed_user_ids == frozenset({123, 456})


def test_safe_commands_are_explicit():
    registry = CommandRegistry("Africa/Porto-Novo")
    assert "Heure locale" in registry.dispatch("/time").text
    assert registry.dispatch("/shutdown").requires_confirmation
    assert "Commande inconnue" in registry.dispatch("dir C:/").text
