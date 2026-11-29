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


def test_demo_mode_follows_the_real_bridge():
    """L'APERÇU ne doit jamais être figé au chargement du module."""
    root = Path(__file__).resolve().parents[1]
    api = (root / "ui" / "src" / "api.ts").read_text(encoding="utf-8")
    app = (root / "ui" / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "export const isDemo" not in api
    assert "export function hasBridge()" in api
    assert "if (!hasBridge()) return demoResponse" in api
    assert "pywebviewready" in app
    assert "window_control" in app
    assert "api?.[action]" not in app


def test_built_ui_has_no_fake_counters():
    root = Path(__file__).resolve().parents[1]
    index = (root / "src" / "jarvis" / "web" / "index.html").read_text(encoding="utf-8")
    assert "CONSOLE LOCALE" in index
    for path in (root / "ui" / "src").rglob("*.ts*"):
        content = path.read_text(encoding="utf-8")
        assert "024 ACTIONS" not in content, path


def test_built_ui_carries_a_local_only_csp():
    root = Path(__file__).resolve().parents[1]
    index = (root / "src" / "jarvis" / "web" / "index.html").read_text(encoding="utf-8")
    assert "http-equiv=\"Content-Security-Policy\"" in index
    assert "default-src 'none'" in index
    assert "connect-src 'none'" in index
    assert "<script>" not in index  # aucun script inline, seul le bundle est chargé
    config = (root / "ui" / "vite.config.ts").read_text(encoding="utf-8")
    assert "jarvis-local-csp" in config
    assert "apply: 'build'" in config


def test_windows_scripts_use_crlf_and_check_webview2():
    """Un ZIP Windows doit garder les labels cmd.exe et les prérequis."""
    root = Path(__file__).resolve().parents[1]
    attributes = (root / ".gitattributes").read_text(encoding="utf-8")
    assert "*.bat text eol=crlf" in attributes
    for name in ("INSTALLER.bat", "DEMARRER.bat"):
        data = (root / name).read_bytes()
        assert data.replace(b"\r\n", b"").find(b"\n") == -1, name
    installer = (root / "INSTALLER.bat").read_text(encoding="utf-8")
    assert ":CHECK_WEBVIEW2" in installer
    assert "WebView2 Runtime n'est pas installe" in installer
    assert "import clr" in installer


def test_ci_covers_the_stabilisation_branch_and_both_suites():
    root = Path(__file__).resolve().parents[1]
    ci = (root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert '"stabilisation/**"' in ci
    assert "python -m pytest -q" in ci
    assert "npm run test" in ci
    assert "npm run build" in ci
    assert "git diff --exit-code -- src/jarvis/web" in ci


def test_installer_never_falls_back_to_a_non_reproducible_install():
    root = Path(__file__).resolve().parents[1]
    installer = (root / "INSTALLER.bat").read_text(encoding="utf-8")
    assert "call npm ci --no-audit --no-fund" in installer
    assert "npm install" not in installer
    assert "call npm run test" in installer
    assert ":UI_TESTS_FAILED" in installer
    assert 'if not exist "src\\jarvis\\web\\index.html"' in installer


def test_built_bundle_referenced_by_index_is_committed():
    import re

    root = Path(__file__).resolve().parents[1]
    index = (root / "src" / "jarvis" / "web" / "index.html").read_text(encoding="utf-8")
    assets = re.findall(r'(?:src|href)="\./assets/([^"]+)"', index)
    assert len(assets) >= 2
    for name in assets:
        assert (root / "src" / "jarvis" / "web" / "assets" / name).is_file(), name
