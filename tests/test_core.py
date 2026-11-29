from __future__ import annotations

from dataclasses import replace
import json

import pytest

from jarvis.actions import CATALOG, SafeActionExecutor
from jarvis.audit import redact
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


def test_memory_refuses_real_secret_shapes(tmp_path):
    store = MemoryStore(tmp_path / "memory.json")
    for value in (
        "Clé : sk-proj-abcdefghijklmnop",
        "jeton ghp_abcdefghijklmnopqrst",
        "AKIAABCDEFGHIJKLMNOP",
        "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.x.y",
    ):
        assert store.remember(value) is False, value
    assert store.snapshot()["facts"] == []
    # Un mot technique ordinaire n'est pas un secret.
    assert store.remember("La tokenisation est utile") is True


def test_failed_write_does_not_change_memory(tmp_path, monkeypatch):
    store = MemoryStore(tmp_path / "memory.json")
    before = store.snapshot()

    def broken_write(self, data=None):
        raise OSError("disk full")

    monkeypatch.setattr(MemoryStore, "_save", broken_write)
    assert store.remember("un fait") is False
    assert store.set_preference("langue", "fr") is False
    assert store.snapshot() == before


def test_memory_normalizes_and_caps_loaded_facts(tmp_path):
    path = tmp_path / "memory.json"
    path.write_text(
        json.dumps({"preferences": {}, "facts": [f"Fait {number}" for number in range(150)]}),
        encoding="utf-8",
    )
    store = MemoryStore(path)
    assert len(store.snapshot()["facts"]) == 100
    assert store.remember(" Fait 99 ") is False  # déjà présent après normalisation
    assert store.forget(" Fait 99 ") is True
    assert store.remember(" Fait 99 ") is True


def test_default_settings_use_the_same_memory_path_as_from_env(monkeypatch):
    monkeypatch.delenv("JARVIS_MEMORY_FILE", raising=False)
    assert Settings().memory_file == Settings.from_env().memory_file


def test_audit_masks_project_and_provider_keys():
    for secret in ("sk-proj-abcdefghijklmnop", "sk-or-EXAMPLE", "ghp_abcdefghijklmnopqrst"):
        assert secret not in redact(f"clé {secret}")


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
