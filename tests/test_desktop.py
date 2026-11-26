"""Garde-fous du démarrage : journal local et erreurs visibles."""

from __future__ import annotations

import logging
import sys
from types import SimpleNamespace

from jarvis.desktop import (
    LOG,
    _RedactingFormatter,
    _STARTUP_HANDLER,
    _configure_logging,
    _open_window,
    _show_error,
)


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


def test_window_uses_local_server_and_restricted_origins(monkeypatch):
    captured = {}

    class FakeApi:
        def __init__(self):
            noop = lambda: None
            self.vision = SimpleNamespace(stop=noop)
            self.barge_in = SimpleNamespace(stop=noop)
            self.hotkey = SimpleNamespace(stop=noop)
            self.assistant = SimpleNamespace(speaker=SimpleNamespace(stop=noop))

    def create_window(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(events=SimpleNamespace(closed=[]))

    fake_webview = SimpleNamespace(
        settings={
            "ALLOWED_ORIGINS": ["*"],
            "ALLOW_DOWNLOADS": True,
            "OPEN_EXTERNAL_LINKS_IN_BROWSER": True,
            "OPEN_DEVTOOLS_IN_DEBUG": True,
        },
        create_window=create_window,
        start=lambda **kwargs: None,
    )
    monkeypatch.setitem(sys.modules, "webview", fake_webview)
    monkeypatch.setattr("jarvis.desktop.DesktopApi", FakeApi)
    _open_window()
    assert captured["http_server"] is True
    assert captured["js_api"].__class__ is FakeApi
    assert fake_webview.settings["ALLOWED_ORIGINS"] == []
    assert fake_webview.settings["ALLOW_DOWNLOADS"] is False
    assert fake_webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] is False
