from __future__ import annotations

import json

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
