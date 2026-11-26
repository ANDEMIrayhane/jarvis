from __future__ import annotations

import json
from threading import Event, Thread

from jarvis.bridge import DesktopApi

BRIDGE_METHODS = (
    "send_message",
    "stop_speaking",
    "listen",
    "get_events",
    "get_dashboard",
    "get_actions",
    "get_installed_apps",
    "save_api_key",
    "configure_provider",
    "set_mode",
    "start_vision",
    "stop_vision",
    "get_modules",
    "verify_module",
    "install_module",
    "uninstall_module",
    "complete_onboarding",
    "request_confirmation",
    "remember_fact",
    "forget_fact",
    "get_history",
    "get_models",
    "pull_model",
    "set_model",
    "set_voice",
    "set_vad",
    "get_hotkey",
    "start_hotkey",
    "stop_hotkey",
    "get_tools",
    "tool_action",
    "tool_undo",
    "get_mission",
    "mission_next",
    "mission_undo",
    "mission_cancel",
)


def decode(raw):
    assert isinstance(raw, str)
    return json.loads(raw)


def test_every_bridge_method_returns_valid_json(settings):
    api = DesktopApi(settings)
    arguments = {
        "send_message": ("bonjour",),
        "save_api_key": ("ollama", "never-stored"),
        "configure_provider": ("ollama", "qwen2.5:3b", False),
        "set_mode": (False,),
        "verify_module": ("audio",),
        "install_module": ("audio", False),
        "uninstall_module": ("audio", False),
        "complete_onboarding": (["audio"], False),
        "request_confirmation": ("install_module", "audio"),
        "remember_fact": ("Fait de test",),
        "forget_fact": ("Fait de test",),
        "pull_model": ("qwen2.5:3b", False),
        "set_model": ("qwen2.5:3b",),
        "set_voice": ("absent.onnx",),
        "set_vad": (True,),
        "tool_action": ("task_list",),
        "tool_undo": ("inconnu:0",),
    }
    for name in BRIDGE_METHODS:
        result = decode(getattr(api, name)(*arguments.get(name, ())))
        assert isinstance(result, (dict, list)), name


def test_dashboard_contains_every_ui_section(settings):
    dashboard = decode(DesktopApi(settings).get_dashboard())
    for key in (
        "system",
        "metrics",
        "vision",
        "speech_available",
        "provider",
        "memory",
        "pending_action",
    ):
        assert key in dashboard


def test_events_are_drained_once(settings):
    api = DesktopApi(settings)
    api.bus.emit("presence", value="listen")
    first = decode(api.get_events())["events"]
    second = decode(api.get_events())["events"]
    assert len(first) == 1
    assert second == []


def test_errors_are_structured_without_traceback(settings):
    api = DesktopApi(settings)

    def broken():
        raise RuntimeError("secret-traceback-details")

    api.modules.list_profiles = broken
    result = decode(api.get_modules())
    assert result["ok"] is False
    assert result["code"] == "internal_error"
    assert "secret-traceback-details" not in json.dumps(result, ensure_ascii=False)


def test_save_api_key_is_called_once(settings, monkeypatch):
    api = DesktopApi(settings)
    calls = []

    def fake_save(provider, key):
        calls.append((provider, key))
        return True

    monkeypatch.setattr(api.assistant.providers, "save_key", fake_save)
    result = decode(api.save_api_key("ollama", "abcd"))
    assert result["ok"] is True
    assert len(calls) == 1


def test_mode_and_memory_are_exposed(settings):
    api = DesktopApi(settings)
    assert decode(api.set_mode(True))["mode"] == "online"
    assert decode(api.remember_fact("Préférence utilisateur"))["ok"] is True
    assert decode(api.forget_fact("Préférence utilisateur"))["ok"] is True
    assert decode(api.get_dashboard())["provider"]["online"] is True


def _token(api, action, target=""):
    result = decode(api.request_confirmation(action, target))
    assert result["ok"] is True, result
    return result["token"]


def test_raw_boolean_is_not_a_confirmation(settings, monkeypatch):
    api = DesktopApi(settings)
    calls = []
    monkeypatch.setattr(api.modules, "install", lambda key, confirmed: calls.append((key, confirmed)) or {"ok": True})
    result = decode(api.install_module("audio", True))
    assert result["code"] == "confirmation_required"
    assert calls == []


def test_confirmation_token_is_bound_to_action_and_single_use(settings, monkeypatch):
    api = DesktopApi(settings)
    calls = []
    monkeypatch.setattr(api.modules, "install", lambda key, confirmed: calls.append((key, confirmed)) or {"ok": True})
    token = _token(api, "install_module", "audio")
    assert decode(api.install_module("vision", token))["code"] == "confirmation_required"
    assert decode(api.install_module("audio", token))["ok"] is True
    assert decode(api.install_module("audio", token))["code"] == "confirmation_required"
    assert calls == [("audio", True)]


def test_confirmation_rejects_unknown_actions_and_targets(settings):
    api = DesktopApi(settings)
    assert decode(api.request_confirmation("shutdown", ""))["code"] == "unknown_confirmation"
    assert decode(api.request_confirmation("install_module", "inconnu"))["code"] == "invalid_target"
    assert decode(api.request_confirmation("pull_model", "../../etc/passwd"))["code"] == "invalid_target"


def test_expired_confirmation_is_refused(settings, monkeypatch):
    api = DesktopApi(settings)
    calls = []
    monkeypatch.setattr(api.modules, "install", lambda key, confirmed: calls.append((key, confirmed)) or {"ok": True})
    api._confirmations.ttl = -1
    token = _token(api, "install_module", "audio")
    assert decode(api.install_module("audio", token))["code"] == "confirmation_required"
    assert calls == []


def test_onboarding_confirmation_normalizes_selection(settings, monkeypatch):
    api = DesktopApi(settings)
    calls = []
    monkeypatch.setattr(
        api.modules,
        "complete_onboarding",
        lambda keys, confirmed: calls.append((keys, confirmed)) or {"ok": True},
    )
    token = _token(api, "complete_onboarding", "vision,audio")
    result = decode(api.complete_onboarding(["audio", "vision"], token))
    assert result["ok"] is True
    assert calls == [(["audio", "vision"], True)]


def test_concurrent_calls_are_serialized_but_events_stay_readable(settings, monkeypatch):
    api = DesktopApi(settings)
    api._busy_timeout = 0.05
    entered = Event()
    release = Event()

    def slow():
        entered.set()
        assert release.wait(2)
        return {"ok": True}

    monkeypatch.setattr(api.modules, "list_profiles", slow)
    worker = Thread(target=lambda: api.get_modules(), daemon=True)
    worker.start()
    assert entered.wait(1)
    assert decode(api.get_modules())["code"] == "busy"
    assert decode(api.get_events())["ok"] is True
    release.set()
    worker.join(timeout=2)
    assert not worker.is_alive()
