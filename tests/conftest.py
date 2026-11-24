from __future__ import annotations

from dataclasses import replace

import pytest

from jarvis.config import Settings


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.delenv("JARVIS_DISABLE_OLLAMA", raising=False)
    monkeypatch.delenv("JARVIS_API_KEY", raising=False)
    monkeypatch.delenv("JARVIS_ONLINE_AI", raising=False)
    return replace(
        Settings.from_env(),
        memory_file=tmp_path / "memory.json",
        provider="ollama",
        model="qwen2.5:3b",
        online=False,
        piper_model=None,
    )
