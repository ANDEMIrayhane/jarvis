from __future__ import annotations

import pytest

from jarvis.actions import CATALOG, SafeActionExecutor
from jarvis.commands import CommandRegistry
from jarvis.config import ConfigurationError, Settings
from jarvis.memory import MemoryStore
from jarvis.metrics import Metrics
from jarvis.planner import TaskPlanner


def test_settings_require_telegram_only_for_bot(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.setenv("TELEGRAM_ALLOWED_USER_IDS", "123")
    settings = Settings.from_env()
    assert settings.telegram_token is None
    with pytest.raises(ConfigurationError):
        settings.require_telegram()


def test_settings_parses_allowlist(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "not-printed")
    monkeypatch.setenv("TELEGRAM_ALLOWED_USER_IDS", "123, 456")
    settings = Settings.from_env().require_telegram()
    assert settings.allowed_user_ids == frozenset({123, 456})


def test_settings_rejects_invalid_allowlist(monkeypatch):
    monkeypatch.setenv("TELEGRAM_ALLOWED_USER_IDS", "abc")
    with pytest.raises(ConfigurationError):
        Settings.from_env()


def test_safe_commands_are_explicit():
    registry = CommandRegistry("Africa/Porto-Novo")
    assert "Heure locale" in registry.dispatch("/time").text
    assert registry.dispatch("/mode").intent == "error"
    assert registry.dispatch("/mode online").intent == "mode"
    assert registry.dispatch("/mode en-ligne").action == "online"
    assert registry.dispatch("/mode hors-ligne").action == "offline"
    assert registry.dispatch("dir C:/").intent == "unknown"


def test_actions_are_an_explicit_allowlist():
    assert set(CATALOG) == {
        "open_calculator",
        "open_notepad",
        "open_browser",
        "lock_workstation",
        "shutdown",
        "cancel_shutdown",
    }
    outcome = SafeActionExecutor().execute("format c:")
    assert outcome.ok is False
    assert "refusée" in outcome.message


def test_memory_is_local_and_persistent(tmp_path):
    path = tmp_path / "memory.json"
    first = MemoryStore(path)
    assert first.set_preference("language", "fr") is True
    assert first.remember("L'utilisateur préfère les réponses courtes") is True
    second = MemoryStore(path)
    assert second.get_preference("language") == "fr"
    assert "réponses courtes" in second.snapshot()["facts"][0]


def test_memory_refuses_secrets(tmp_path):
    store = MemoryStore(tmp_path / "memory.json")
    assert store.set_preference("api_key", "super-secret") is False
    assert store.remember("token: super-secret") is False
    assert store.snapshot() == {"preferences": {}, "facts": []}


def test_memory_forget_and_fact_limit(tmp_path):
    store = MemoryStore(tmp_path / "memory.json")
    for number in range(105):
        store.remember(f"Fait {number}")
    assert len(store.snapshot()["facts"]) == 100
    assert store.forget("Fait 104") is True
    assert len(store.snapshot()["facts"]) == 99


def test_planner_distinguishes_simple_and_mission():
    planner = TaskPlanner()
    assert planner.classify("quelle heure est-il").kind == "simple"
    assert planner.classify("organise mes fichiers puis prépare un rapport").kind == "mission"
    assert planner.classify(" ".join(["mot"] * 15)).kind == "mission"


def test_metrics_are_consistent():
    metrics = Metrics()
    metrics.record("open_notepad", True)
    metrics.record("shutdown", False)
    snapshot = metrics.snapshot()
    assert snapshot["total"] == 2
    assert snapshot["successful"] == 1
    assert snapshot["failed"] == 1
    assert snapshot["last_action"] == "shutdown"
