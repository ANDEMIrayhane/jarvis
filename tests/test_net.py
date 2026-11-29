"""Garde-fous du périmètre réseau : loopback réel et redirections."""

from __future__ import annotations

import pytest
from urllib import request
from urllib.error import URLError
from urllib.request import Request

from jarvis.net import GuardedRedirect, is_http_url, is_loopback, urlopen_allowed


@pytest.mark.parametrize(
    "url,expected",
    [
        ("http://127.0.0.1:11434", True),
        ("http://127.42.1.9:11434", True),
        ("http://localhost:11434", True),
        ("http://LOCALHOST.:11434", True),
        ("http://[::1]:11434", True),
        ("http://127.attacker.tld", False),
        ("http://127.evil.example/api", False),
        ("http://127.0.0.1.attacker.tld", False),
        ("http://192.168.1.10", False),
        ("https://api.openrouter.ai/v1", False),
        ("file:///C:/secret", False),
        ("http://user@127.0.0.1", False),
        ("not-an-url", False),
    ],
)
def test_loopback_uses_ip_parsing(url, expected):
    assert is_loopback(url) is expected


def test_http_url_accepts_remote_but_not_file_or_credentials():
    assert is_http_url("https://api.anthropic.com/v1/messages") is True
    assert is_http_url("file:///C:/secret") is False
    assert is_http_url("ftp://127.0.0.1/x") is False


def test_redirect_handler_revalidates_each_hop():
    handler = GuardedRedirect(allow_remote=False)
    req = Request("http://127.0.0.1:11434/api/chat")
    assert handler.redirect_request(req, None, 302, "Found", {}, "http://127.0.0.2:11434/x") is not None
    for target in ("http://127.attacker.tld/x", "https://example.com/prompt", "file:///C:/secret"):
        with pytest.raises(URLError):
            handler.redirect_request(req, None, 308, "Permanent", {}, target)


def test_remote_redirect_is_allowed_only_in_online_mode():
    req = Request("https://api.openrouter.ai/v1/chat/completions")
    guarded = GuardedRedirect(allow_remote=False)
    online = GuardedRedirect(allow_remote=True)
    with pytest.raises(URLError):
        guarded.redirect_request(req, None, 302, "Found", {}, "https://backup.example/v1")
    assert online.redirect_request(req, None, 302, "Found", {}, "https://backup.example/v1") is not None


def test_offline_mode_installs_no_proxy(monkeypatch):
    seen = []

    class FakeOpener:
        def open(self, *args, **kwargs):
            raise URLError("pas de socket")

    def fake_build_opener(*handlers):
        seen.extend(handlers)
        return FakeOpener()

    monkeypatch.setattr("jarvis.net.request.build_opener", fake_build_opener)
    with pytest.raises(URLError):
        urlopen_allowed("http://127.0.0.1:11434/api/chat", allow_remote=False)
    assert any(
        isinstance(handler, request.ProxyHandler) and handler.proxies == {}
        for handler in seen
    )


def test_online_mode_keeps_the_default_proxy_behaviour(monkeypatch):
    seen = []

    class FakeOpener:
        def open(self, *args, **kwargs):
            raise URLError("pas de socket")

    def fake_build_opener(*handlers):
        seen.extend(handlers)
        return FakeOpener()

    monkeypatch.setattr("jarvis.net.request.build_opener", fake_build_opener)
    with pytest.raises(URLError):
        urlopen_allowed("https://api.example.test/v1", allow_remote=True)
    assert not any(isinstance(handler, request.ProxyHandler) for handler in seen)


def test_urlopen_allowed_refuses_before_opening_socket(monkeypatch):
    opened = []

    def forbidden(*args, **kwargs):
        opened.append(args)
        raise AssertionError("le socket ne doit pas être ouvert")

    monkeypatch.setattr("jarvis.net.request.build_opener", forbidden)
    with pytest.raises(URLError):
        urlopen_allowed("http://127.attacker.tld/api/chat", allow_remote=False)
    assert opened == []
