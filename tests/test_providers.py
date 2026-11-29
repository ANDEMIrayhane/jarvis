from __future__ import annotations

from dataclasses import replace

import pytest

from jarvis.config import Settings
from jarvis.events import EventBus
from jarvis.providers import SUPPORTED, ProviderRouter


class FakeCredentials:
    def __init__(self, key: str | None = None) -> None:
        self.key = key
        self.saved: tuple[str, str] | None = None

    def get(self, provider: str) -> str | None:
        return self.key

    def save(self, provider: str, api_key: str) -> bool:
        self.saved = (provider, api_key)
        self.key = api_key
        return True

    def delete(self, provider: str) -> bool:
        self.key = None
        return True


def test_provider_catalog_is_explicit(settings):
    router = ProviderRouter(settings)
    assert set(SUPPORTED) == {"ollama", "openrouter", "anthropic", "gemini"}
    assert set(router.status()["supported"]) == set(SUPPORTED)


def test_remote_provider_is_blocked_offline(settings):
    bus = EventBus()
    router = ProviderRouter(replace(settings, provider="openrouter", online=False), FakeCredentials("key"), bus)
    assert router.ask("bonjour", "systeme") is None
    assert any(event["code"] == "online_ai_requirement" for event in bus.peek())


def test_remote_provider_requires_a_key(settings):
    router = ProviderRouter(replace(settings, provider="anthropic", online=True), FakeCredentials(None))
    assert router.ask("bonjour", "systeme") is None
    assert router.status()["key_configured"] is False


def test_save_key_rejects_unknown_provider(settings):
    credentials = FakeCredentials()
    router = ProviderRouter(settings, credentials)
    assert router.save_key("inconnu", "secret") is False
    assert credentials.saved is None


def test_configuration_is_validated(settings):
    router = ProviderRouter(settings)
    try:
        router.configure("inconnu")
    except ValueError:
        pass
    else:
        raise AssertionError("Un fournisseur inconnu doit être refusé")
    router.configure("gemini", "gemini-2.5-flash", True)
    status = router.status()
    assert status["provider"] == "gemini"
    assert status["model"] == "gemini-2.5-flash"
    assert status["online"] is True


def test_ollama_failure_is_silent_and_local(settings, monkeypatch):
    def failing_post(*args, **kwargs):
        raise OSError("no local server")

    monkeypatch.setattr(ProviderRouter, "_post", staticmethod(failing_post))
    bus = EventBus()
    router = ProviderRouter(settings, bus=bus)
    assert router.ask("bonjour", "systeme") is None
    assert any(event["code"] == "ollama_unavailable" for event in bus.peek())


def test_settings_fallback_for_unknown_provider(monkeypatch):
    monkeypatch.setenv("JARVIS_PROVIDER", "inconnu")
    assert Settings.from_env().provider == "inconnu"
    assert ProviderRouter(Settings.from_env()).config.name == "ollama"


def test_remote_ollama_endpoint_is_blocked_offline(settings):
    bus = EventBus()
    router = ProviderRouter(
        replace(settings, base_url="https://ollama.example.com", online=False), bus=bus
    )
    assert router.ask("bonjour", "systeme") is None
    assert any(event["code"] == "remote_ollama_blocked" for event in bus.peek())


def test_loopback_ollama_endpoint_is_allowed(settings, monkeypatch):
    monkeypatch.setattr(ProviderRouter, "_ollama", lambda self, text, system: "réponse locale")
    router = ProviderRouter(replace(settings, base_url="http://127.0.0.1:11434"))
    assert router.ask("bonjour", "systeme") == "réponse locale"


def _fake_stream(*lines):
    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def __iter__(self):
            for line in lines:
                if isinstance(line, BaseException):
                    raise line
                yield line

    return Stream()


def test_interrupted_stream_is_not_reported_as_an_answer(settings, monkeypatch):
    bus = EventBus()
    router = ProviderRouter(settings, bus=bus)
    monkeypatch.setattr(
        "jarvis.providers.urlopen_allowed",
        lambda *a, **k: _fake_stream(
            b'{"message":{"content":"Bon"}}\n', OSError("flux coupé")
        ),
    )
    tokens = []
    router.on_token = tokens.append
    assert router.ask("bonjour", "systeme") is None
    assert tokens == ["Bon"]
    errors = [event for event in bus.peek() if event["kind"] == "provider:error"]
    assert any(event["code"] == "ollama_stream_failed" for event in errors)


def test_failing_token_callback_stops_the_stream(settings, monkeypatch):
    bus = EventBus()
    router = ProviderRouter(settings, bus=bus)
    monkeypatch.setattr(
        "jarvis.providers.urlopen_allowed",
        lambda *a, **k: _fake_stream(
            b'{"message":{"content":"Bon"}}\n',
            b'{"message":{"content":"jour"}}\n',
        ),
    )

    def broken_token(piece):
        assert piece == "Bon"
        raise RuntimeError("UI fermée")

    router.on_token = broken_token
    assert router.ask("bonjour", "systeme") is None
    assert any(event["code"] == "stream_callback_failed" for event in bus.peek())


def test_model_name_is_validated_on_every_configuration_path(settings):
    router = ProviderRouter(settings)
    for candidate in ("x?a=1#", "../modele", "modele@hote", "a/b"):
        with pytest.raises(ValueError):
            router.configure("gemini", candidate, True)
    assert router.config.model == settings.model
