"""Garde-fous d'architecture : dépendances et contrats structurants."""

from __future__ import annotations

from pathlib import Path

from jarvis.config import Settings
from jarvis.memory import MemoryStore
from jarvis.planner import TaskPlanner
from jarvis.providers import SUPPORTED, ProviderRouter


def test_memory_is_local_and_persistent(tmp_path):
    path = tmp_path / "memory.json"
    first = MemoryStore(path)
    first.set_preference("language", "fr")
    first.remember("L'utilisateur préfère les réponses courtes")
    second = MemoryStore(path)
    assert second.get_preference("language") == "fr"
    assert "réponses courtes" in second.snapshot()["facts"][0]


def test_planner_distinguishes_simple_and_mission():
    planner = TaskPlanner()
    assert planner.classify("quelle heure est-il").kind == "simple"
    assert planner.classify("organise mes fichiers puis prépare un rapport").kind == "mission"


def test_provider_catalog_is_explicit(settings):
    router = ProviderRouter(settings)
    assert set(SUPPORTED) == {"ollama", "openrouter", "anthropic", "gemini"}
    assert set(router.status()["supported"]) == set(SUPPORTED)


def test_frontend_never_contains_a_provider_endpoint():
    root = Path(__file__).resolve().parents[1]
    sources = (root / "ui" / "src").rglob("*.ts*")
    forbidden = ("api.anthropic.com", "openrouter.ai", "generativelanguage.googleapis.com")
    for path in sources:
        content = path.read_text(encoding="utf-8")
        for endpoint in forbidden:
            assert endpoint not in content, (path, endpoint)


def test_no_secret_is_committed():
    root = Path(__file__).resolve().parents[1]
    suspicious = ("JARVIS_API_KEY=", "TELEGRAM_BOT_TOKEN=", "sk-ant-", "sk-or-")
    for path in root.rglob("*"):
        if not path.is_file() or any(part in {".git", "node_modules", "tests"} for part in path.parts):
            continue
        if "web/assets" in str(path):
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for marker in suspicious:
            assert marker not in content, path


def test_built_ui_has_no_fake_counters():
    root = Path(__file__).resolve().parents[1]
    index = (root / "src" / "jarvis" / "web" / "index.html").read_text(encoding="utf-8")
    assert "CONSOLE LOCALE" in index
    for path in (root / "ui" / "src").rglob("*.ts*"):
        content = path.read_text(encoding="utf-8")
        assert "024 ACTIONS" not in content, path
