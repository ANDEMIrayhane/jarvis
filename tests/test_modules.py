from jarvis.audio import Microphone
from jarvis.module_manager import ModuleManager


def test_audio_missing_dependency_is_user_facing(monkeypatch):
    real_import = __import__

    def blocked(name, *args, **kwargs):
        if name in {"sounddevice", "soundfile"}:
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", blocked)
    result = Microphone().listen()
    assert result["ok"] is False
    assert result["code"] == "module_missing"
    assert result["action"] == "open_module_manager"


def test_module_install_requires_confirmation(tmp_path):
    manager = ModuleManager(tmp_path)
    result = manager.install("audio", confirmed=False)
    assert result["ok"] is False
    assert result["code"] == "confirmation_required"
