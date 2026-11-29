"""Garde-fous du démarrage : journal local et erreurs visibles."""

from __future__ import annotations

import logging
import sys
from types import SimpleNamespace

import pytest

from jarvis.desktop import (
    LOG,
    _RedactingFormatter,
    _STARTUP_HANDLER,
    _configure_logging,
    _open_window,
    _show_error,
)
from jarvis.bridge import PUBLIC_METHODS


def test_startup_log_is_local_and_redacts_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    root = logging.getLogger()
    previous_level = root.level
    try:
        path = _configure_logging()
        assert path is not None
        assert path == tmp_path / "Jarvis" / "startup.log"
        assert path.parent.is_dir()

        LOG.info("clé sk-ant-TESTVALUE")
        content = path.read_text(encoding="utf-8")
        assert "sk-ant-TESTVALUE" not in content
        assert "[MASQUÉ]" in content
    finally:
        for handler in list(root.handlers):
            if getattr(handler, _STARTUP_HANDLER, False):
                root.removeHandler(handler)
                handler.close()
        root.setLevel(previous_level)


def test_redacting_formatter_masks_known_prefixes():
    formatter = _RedactingFormatter("%(message)s")
    record = logging.LogRecord(
        "jarvis.desktop", logging.INFO, __file__, 1, "clé sk-or-EXAMPLE", (), None
    )
    rendered = formatter.format(record)
    assert "sk-or-EXAMPLE" not in rendered
    assert "[MASQUÉ]" in rendered


def test_native_dialog_is_ignored_outside_windows(monkeypatch):
    monkeypatch.setattr("jarvis.desktop.platform.system", lambda: "Linux")
    _show_error("message de test")


def test_window_exposes_only_named_functions_and_uses_the_http_server(monkeypatch):
    captured: dict[str, object] = {}
    exposed: list[str] = []
    started: dict[str, object] = {}
    stopped: list[str] = []

    instances: list[object] = []

    class FakeApi:
        def __init__(self):
            self.attached = []
            instances.append(self)

        def __getattr__(self, name):
            return lambda *args, **kwargs: "{}"

        def _attach_window(self, window):
            self.attached.append(window)

        def shutdown(self):
            stopped.append("shutdown")

    class FakeEvent(list):
        def __iadd__(self, handler):
            self.append(handler)
            return self

    class FakeWindow:
        def __init__(self):
            self.events = SimpleNamespace(closed=FakeEvent())

        def expose(self, *functions):
            exposed.extend(function.__name__ for function in functions)

    holder: dict[str, object] = {}

    def create_window(**kwargs):
        captured.update(kwargs)
        holder["window"] = FakeWindow()
        return holder["window"]

    fake_webview = SimpleNamespace(
        settings={
            "ALLOW_DOWNLOADS": True,
            "ALLOW_FILE_URLS": True,
            "OPEN_EXTERNAL_LINKS_IN_BROWSER": False,
            "OPEN_DEVTOOLS_IN_DEBUG": True,
        },
        create_window=create_window,
        start=lambda **kwargs: started.update(kwargs),
    )
    monkeypatch.setitem(sys.modules, "webview", fake_webview)
    monkeypatch.setattr("jarvis.desktop.DesktopApi", FakeApi)
    _open_window()

    # Aucun objet Python n'est confié à pywebview : pas d'exploration
    # récursive, donc pas de chemin `assistant.handle`.
    assert captured["js_api"] is None
    assert "http_server" not in captured
    assert started["http_server"] is True
    assert set(exposed) == set(PUBLIC_METHODS)
    assert "window_control" in exposed
    assert instances[0].attached == [holder["window"]]  # type: ignore[attr-defined]
    assert fake_webview.settings["ALLOW_DOWNLOADS"] is False
    assert fake_webview.settings["ALLOW_FILE_URLS"] is False
    assert fake_webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] is True
    assert fake_webview.settings["OPEN_DEVTOOLS_IN_DEBUG"] is False
    assert "ALLOWED_ORIGINS" not in fake_webview.settings

    window = holder["window"]
    window.events.closed[0]()
    assert stopped == ["shutdown"]


def _prepare_fake_webview(monkeypatch):
    captured: dict[str, object] = {}
    exposed: list[str] = []
    started: dict[str, object] = {}

    class FakeApi:
        def __getattr__(self, name):
            return lambda *args, **kwargs: "{}"

        def shutdown(self):
            pass

    class FakeEvent(list):
        def __iadd__(self, handler):
            self.append(handler)
            return self

    class FakeWindow:
        def __init__(self):
            self.events = SimpleNamespace(closed=FakeEvent())

        def expose(self, *functions):
            exposed.extend(function.__name__ for function in functions)

    fake_webview = SimpleNamespace(
        settings={
            "ALLOW_DOWNLOADS": True,
            "ALLOW_FILE_URLS": True,
            "OPEN_EXTERNAL_LINKS_IN_BROWSER": False,
            "OPEN_DEVTOOLS_IN_DEBUG": True,
        },
        create_window=lambda **kwargs: (captured.update(kwargs), FakeWindow())[1],
        start=lambda **kwargs: started.update(kwargs),
    )
    monkeypatch.setitem(sys.modules, "webview", fake_webview)
    monkeypatch.setattr("jarvis.desktop.DesktopApi", FakeApi)
    return captured, exposed, started


def test_windows_forces_edge_chromium(monkeypatch):
    _, _, started = _prepare_fake_webview(monkeypatch)
    monkeypatch.setattr("jarvis.desktop.platform.system", lambda: "Windows")
    monkeypatch.setattr("jarvis.desktop.install_webview_guard", lambda: True)
    _open_window()
    assert started["gui"] == "edgechromium"
    assert started["http_server"] is True


def test_windows_refuses_to_start_without_webview2(monkeypatch):
    _prepare_fake_webview(monkeypatch)
    monkeypatch.setattr("jarvis.desktop.platform.system", lambda: "Windows")
    monkeypatch.setattr("jarvis.desktop.install_webview_guard", lambda: False)
    with pytest.raises(SystemExit, match="WebView2"):
        _open_window()


def test_missing_expose_fails_loudly(monkeypatch):
    class FakeApi:
        def __getattr__(self, name):
            return lambda *args, **kwargs: "{}"

        def shutdown(self):
            pass

    class FakeWindow:
        def __init__(self):
            self.events = SimpleNamespace(closed=[])

    fake_webview = SimpleNamespace(
        settings={},
        create_window=lambda **kwargs: FakeWindow(),
        start=lambda **kwargs: None,
    )
    monkeypatch.setitem(sys.modules, "webview", fake_webview)
    monkeypatch.setattr("jarvis.desktop.DesktopApi", FakeApi)
    try:
        _open_window()
    except SystemExit as exc:
        assert "Window.expose" in str(exc)
    else:  # pragma: no cover - le contraire est un échec de sécurité
        raise AssertionError("Un pywebview sans Window.expose doit être refusé.")
