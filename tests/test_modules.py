from __future__ import annotations

import re
import tomllib
from pathlib import Path

from jarvis.audio import Microphone
from jarvis.module_manager import PROFILES, ModuleManager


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


def test_unknown_module_is_rejected(tmp_path):
    try:
        ModuleManager(tmp_path).verify("inconnu")
    except ValueError:
        pass
    else:
        raise AssertionError("Un profil inconnu doit être refusé")


def test_profiles_match_declared_extras():
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    extras = data["project"]["optional-dependencies"]

    def package_name(requirement: str) -> str:
        return re.split(r"[<>=!~\[]", requirement)[0].strip().casefold()

    all_packages = {package_name(item) for item in extras["all"]}
    declared = {profile.extra for profile in PROFILES if profile.extra}
    assert declared <= set(extras)
    for extra in declared:
        for requirement in extras[extra]:
            assert package_name(requirement) in all_packages, (extra, requirement)


def test_profiles_are_explicit_and_complete():
    keys = [profile.key for profile in PROFILES]
    assert len(keys) == len(set(keys)) == 10
    assert {"core", "desktop", "audio", "tts", "vision", "monitoring", "local_ai", "online_ai", "automation", "hotkey"} == set(keys)
    for profile in PROFILES:
        assert profile.label
        assert profile.description
