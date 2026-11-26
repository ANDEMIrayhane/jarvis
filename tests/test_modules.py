from __future__ import annotations

import re
import subprocess
import tomllib
from pathlib import Path

import pytest

from jarvis.audio import Microphone
from jarvis.events import EventBus
from jarvis.module_manager import PROFILES, InstallManifest, ModuleManager

ROOT = Path(__file__).resolve().parents[1]


def make_manager(tmp_path, bus=None):
    """Racine projet réelle (pour pyproject.toml) et manifeste isolé par test."""
    return ModuleManager(ROOT, state_file=tmp_path / "install-state.json", bus=bus)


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
    manager = make_manager(tmp_path)
    result = manager.install("audio", confirmed=False)
    assert result["ok"] is False
    assert result["code"] == "confirmation_required"


def test_unknown_module_is_rejected(tmp_path):
    try:
        make_manager(tmp_path).verify("inconnu")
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
    assert {profile.key for profile in PROFILES if profile.required} == {"core", "desktop"}


def test_manifest_persists_choices_and_rejects_corruption(tmp_path):
    path = tmp_path / "Jarvis" / "install-state.json"
    first = InstallManifest(path)
    assert first.snapshot()["onboarding_done"] is False
    first.mark_onboarding(["core", "audio"])
    first.record("audio", "install", {"ok": False, "code": "install_failed", "message": "réseau"})

    second = InstallManifest(path)
    restored = second.snapshot()
    assert restored["onboarding_done"] is True
    assert restored["selected"] == ["core", "audio"]
    assert restored["records"]["audio"][0]["status"] == "failed"
    assert restored["records"]["audio"][0]["message"] == "réseau"
    assert "api_key" not in path.read_text(encoding="utf-8")

    path.write_text("{ceci n'est pas du JSON", encoding="utf-8")
    assert InstallManifest(path).snapshot()["onboarding_done"] is False


def test_install_records_real_failure_and_emits_event(tmp_path, monkeypatch):
    bus = EventBus()
    manager = make_manager(tmp_path, bus=bus)
    monkeypatch.setattr(
        manager, "_python_available", lambda name: name != "keyboard"
    )
    monkeypatch.setattr(
        "jarvis.module_manager.subprocess.run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args=[], returncode=1, stderr="échec réseau"),
    )

    result = manager.install("hotkey", confirmed=True)
    assert result["ok"] is False
    assert result["code"] == "install_failed"
    manifest = manager.manifest.snapshot()
    assert manifest["records"]["hotkey"][0]["status"] == "failed"
    assert any(event["kind"] == "module:failed" for event in bus.peek())


def test_onboarding_requires_confirmation_then_persists_selection(tmp_path, monkeypatch):
    manager = make_manager(tmp_path)
    monkeypatch.setattr(manager, "_python_available", lambda name: True)

    pending = manager.complete_onboarding(["hotkey"], confirmed=False)
    assert pending["code"] == "confirmation_required"
    assert manager.manifest.snapshot()["onboarding_done"] is False

    unknown = None
    try:
        manager.complete_onboarding(["inconnu"], confirmed=True)
    except ValueError as exc:
        unknown = exc
    assert unknown is not None
    assert manager.manifest.snapshot()["onboarding_done"] is False

    done = manager.complete_onboarding('["hotkey"]', confirmed=True)
    assert done["code"] == "onboarding_done"
    assert done["selected"] == ["core", "desktop", "hotkey"]
    assert done["ok"] is True
    assert manager.manifest.snapshot()["onboarding_done"] is True


def test_uninstall_protects_required_and_shared_packages(tmp_path, monkeypatch):
    manager = make_manager(tmp_path)
    assert manager.uninstall("core", confirmed=True)["code"] == "required_module"
    assert manager.uninstall("hotkey", confirmed=False)["code"] == "confirmation_required"

    audio = next(profile for profile in PROFILES if profile.key == "audio")
    packages = manager._exclusive_packages(audio)
    assert "faster-whisper" in packages
    assert "sounddevice" not in packages  # partagé avec la voix Piper
    assert "soundfile" not in packages


def test_uninstall_records_result_and_notes_external_binary(tmp_path, monkeypatch):
    bus = EventBus()
    manager = make_manager(tmp_path, bus=bus)
    monkeypatch.setattr(manager, "_python_available", lambda name: name != "keyboard")
    calls = []
    monkeypatch.setattr(
        "jarvis.module_manager.subprocess.run",
        lambda command, **kwargs: (calls.append(command), subprocess.CompletedProcess(args=command, returncode=0, stdout="ok"))[1],
    )

    result = manager.uninstall("hotkey", confirmed=True)
    assert result["ok"] is True
    assert result["packages"] == ["keyboard"]
    assert calls[0][-1] == "keyboard"
    assert manager.manifest.snapshot()["records"]["hotkey"][0]["operation"] == "uninstall"
    assert any(event["kind"] == "module:uninstalled" for event in bus.peek())


def test_onboarding_never_claims_success_after_a_real_failure(tmp_path, monkeypatch):
    manager = make_manager(tmp_path)
    monkeypatch.setattr(manager, "_python_available", lambda name: True)

    def fake_install(key, confirmed, progress=None, cancel=None):
        if key == "audio":
            return {"ok": False, "code": "install_failed", "message": "échec réel"}
        return {"ok": True, "code": "already_ready", "message": "déjà prêt"}

    monkeypatch.setattr(manager, "install", fake_install)
    result = manager.complete_onboarding(["audio"], confirmed=True)
    assert result["ok"] is False
    assert result["code"] == "onboarding_partial"
    assert result["failed"] == ["audio"]
    assert "audio" in result["message"]
    assert result["ready"] == 2


def test_cancelled_install_reports_cancellation_not_success(tmp_path, monkeypatch):
    manager = make_manager(tmp_path)
    monkeypatch.setattr(manager, "_python_available", lambda name: name != "keyboard")
    progress = []
    monkeypatch.setattr(
        manager,
        "_run_command",
        lambda *args, **kwargs: (
            subprocess.CompletedProcess(args=[], returncode=0),
            True,
        ),
    )
    result = manager.install(
        "hotkey", confirmed=True, progress=progress.append, cancel=lambda: True
    )
    assert result["ok"] is False
    assert result["code"] == "cancelled"
    assert progress and progress[-1] == result["message"]
    assert manager.manifest.snapshot()["records"]["hotkey"][0]["status"] == "failed"
