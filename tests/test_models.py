from __future__ import annotations

import pytest

from jarvis.models import ModelCatalog


def test_disabled_ollama_never_reaches_the_network(monkeypatch):
    monkeypatch.setenv("JARVIS_DISABLE_OLLAMA", "1")

    def forbidden(*args, **kwargs):
        raise AssertionError("Ollama désactivé : aucune requête attendue")

    monkeypatch.setattr("jarvis.models.urlopen_allowed", forbidden)
    catalog = ModelCatalog(online=True)
    assert catalog.ollama_models() == []
    assert catalog.pull_ollama("qwen2.5:3b", True)["code"] == "ollama_disabled"


def test_successful_download_is_verified_against_the_local_catalog(monkeypatch):
    class Response:
        def __init__(self, body):
            self.body = body

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return self.body

    def fake_urlopen(url, *args, **kwargs):
        if str(url).endswith("/api/tags"):
            return Response(b'{"models":[{"name":"qwen2.5:3b"}]}')
        return Response(b'{"status":"success"}')

    monkeypatch.setattr("jarvis.models.urlopen_allowed", fake_urlopen)
    catalog = ModelCatalog()
    result = catalog.pull_ollama("qwen2.5:3b", True)
    assert result["ok"] is True
    assert result["code"] == "downloaded"
    assert "vérifié" in result["message"]


def test_remote_base_is_blocked_offline(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Base distante : aucune requête attendue hors ligne")

    monkeypatch.setattr("jarvis.models.urlopen_allowed", forbidden)
    catalog = ModelCatalog(base_url="https://ollama.example.test", online=False)
    assert catalog.ollama_models() == []
    assert catalog.pull_ollama("qwen2.5:3b", True)["code"] == "remote_blocked"


@pytest.mark.parametrize("model", ["", "../x", "a?b", "a#b", "a/b", "a b"])
def test_invalid_model_names_are_refused(model):
    assert ModelCatalog.pull_ollama(ModelCatalog(), model, True)["code"] == "invalid_model"
