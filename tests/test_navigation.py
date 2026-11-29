"""Contrat de navigation : une seule origine loopback, pas de repli local."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from jarvis.navigation import is_safe_target, install_navigation_guard

ORIGIN = "http://127.0.0.1:42317/"


@pytest.mark.parametrize(
    "target, expected",
    [
        ("about:blank", True),
        (ORIGIN, True),
        (ORIGIN + "assets/index.js", True),
        ("http://127.0.0.1:42317/#/reglages", True),
        ("http://127.0.0.1:9999/", False),
        ("http://localhost:42317/", False),
        ("https://127.0.0.1:42317/", False),
        ("http://evil.example:42317/", False),
        ("http://user@127.0.0.1:42317/", False),
        ("file:///C:/Windows/System32/", False),
        ("data:text/html,<script>alert(1)</script>", False),
        ("javascript:alert(1)", False),
        ("ftp://127.0.0.1:42317/", False),
        ("", False),
        (None, False),
    ],
)
def test_only_loopback_origin_is_allowed(target, expected):
    assert is_safe_target(target, ORIGIN) is expected


def test_no_origin_means_no_navigation():
    assert is_safe_target("about:blank", None) is True
    assert is_safe_target(ORIGIN, None) is False


class FakeArgs:
    def __init__(self, uri):
        self.uri = uri
        self.cancelled = False
        self.handled = False

    def get_Uri(self):
        return self.uri

    def set_Cancel(self, value):
        self.cancelled = bool(value)

    def set_Handled(self, value):
        self.handled = bool(value)


class FakeChrome:
    def __init__(self):
        self.loaded: list[str] = []
        self.pywebview_window = SimpleNamespace(_url_prefix=ORIGIN)

    def on_navigation_start(self, sender, args):
        raise AssertionError("le garde n'a pas été installé")

    def on_new_window_request(self, sender, args):
        raise AssertionError("le garde n'a pas été installé")

    def load_url(self, url):
        self.loaded.append(url)


def fresh_chrome():
    """Classe neuve : le garde est un patch de classe, pas d'instance."""

    class Chrome(FakeChrome):
        pass

    return Chrome


def test_guard_is_idempotent_and_cancels_external_navigation():
    fake_chrome = fresh_chrome()
    edge = SimpleNamespace(EdgeChrome=fake_chrome)
    assert install_navigation_guard(edge) is True
    assert install_navigation_guard(edge) is False

    chrome = fake_chrome()
    external = FakeArgs("https://evil.example/")
    chrome.on_navigation_start(None, external)
    assert external.cancelled is True

    internal = FakeArgs(ORIGIN + "assets/index.js")
    chrome.on_navigation_start(None, internal)
    assert internal.cancelled is False

    about = FakeArgs("about:blank")
    chrome.on_navigation_start(None, about)
    assert about.cancelled is False


def test_new_windows_are_refused_except_same_origin():
    fake_chrome = fresh_chrome()
    edge = SimpleNamespace(EdgeChrome=fake_chrome)
    install_navigation_guard(edge)
    chrome = fake_chrome()

    external = FakeArgs("https://evil.example/")
    chrome.on_new_window_request(None, external)
    assert external.handled is True
    assert chrome.loaded == []

    internal = FakeArgs(ORIGIN + "aide.html")
    chrome.on_new_window_request(None, internal)
    assert internal.handled is True
    assert chrome.loaded == [ORIGIN + "aide.html"]
