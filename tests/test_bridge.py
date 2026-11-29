from __future__ import annotations

import json
from threading import Event, Thread
from types import SimpleNamespace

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
    "get_tasks",
    "cancel_task",
    "wait_task",
    "confirm_action",
    "window_control",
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
        "confirm_action": ("shutdown", "jeton-inexistant"),
        "window_control": ("",),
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
    api._bus.emit("presence", value="listen")
    first = decode(api.get_events())["events"]
    second = decode(api.get_events())["events"]
    assert len(first) == 1
    assert second == []


def test_errors_are_structured_without_traceback(settings):
    api = DesktopApi(settings)

    def broken():
        raise RuntimeError("secret-traceback-details")

    api._modules.list_profiles = broken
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

    monkeypatch.setattr(api._assistant.providers, "save_key", fake_save)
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
    monkeypatch.setattr(api._modules, "install", lambda key, confirmed: calls.append((key, confirmed)) or {"ok": True})
    result = decode(api.install_module("audio", True))
    assert result["code"] == "confirmation_required"
    assert calls == []


def test_confirmation_token_is_bound_to_action_and_single_use(settings, monkeypatch):
    api = DesktopApi(settings)
    calls = []
    monkeypatch.setattr(
        api._modules,
        "install",
        lambda key, confirmed, **kwargs: calls.append((key, confirmed)) or {"ok": True},
    )
    token = _token(api, "install_module", "audio")
    assert decode(api.install_module("vision", token))["code"] == "confirmation_required"
    started = decode(api.install_module("audio", token))
    assert started["ok"] is True
    assert started["code"] == "task_started"
    assert decode(api.wait_task(started["task_id"]))["ok"] is True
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
    monkeypatch.setattr(api._modules, "install", lambda key, confirmed: calls.append((key, confirmed)) or {"ok": True})
    api._confirmations.ttl = -1
    token = _token(api, "install_module", "audio")
    assert decode(api.install_module("audio", token))["code"] == "confirmation_required"
    assert calls == []


def test_onboarding_confirmation_normalizes_selection(settings, monkeypatch):
    api = DesktopApi(settings)
    calls = []
    monkeypatch.setattr(
        api._modules,
        "complete_onboarding",
        lambda keys, confirmed, **kwargs: calls.append((keys, confirmed)) or {"ok": True},
    )
    token = _token(api, "complete_onboarding", "vision,audio")
    result = decode(api.complete_onboarding(["audio", "vision"], token))
    assert result["ok"] is True
    assert result["code"] == "task_started"
    assert decode(api.wait_task(result["task_id"]))["ok"] is True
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

    monkeypatch.setattr(api._modules, "list_profiles", slow)
    worker = Thread(target=lambda: api.get_modules(), daemon=True)
    worker.start()
    assert entered.wait(1)
    assert decode(api.get_modules())["code"] == "busy"
    assert decode(api.get_events())["ok"] is True
    release.set()
    worker.join(timeout=2)
    assert not worker.is_alive()


def test_long_task_reports_progress_then_the_real_failure(settings, monkeypatch):
    api = DesktopApi(settings)

    def slow_install(key, confirmed, progress=None, cancel=None):
        progress("Étape intermédiaire réelle")
        return {"ok": False, "code": "install_failed", "message": "échec vérifié"}

    monkeypatch.setattr(api._modules, "install", slow_install)
    started = decode(api.install_module("audio", _token(api, "install_module", "audio")))
    assert started["code"] == "task_started"
    done = decode(api.wait_task(started["task_id"]))
    assert done["status"] == "failed"
    assert done["result"]["code"] == "install_failed"
    tasks = decode(api.get_tasks())["tasks"]
    assert tasks[-1]["status"] == "failed"
    assert tasks[-1]["result"]["ok"] is False
    kinds = [event["kind"] for event in decode(api.get_events())["events"]]
    assert kinds.count("task:started") == 1
    assert "task:progress" in kinds
    assert "task:failed" in kinds


def test_only_one_durable_task_runs_at_a_time(settings, monkeypatch):
    api = DesktopApi(settings)
    entered = Event()
    release = Event()

    def blocking(key, confirmed, progress=None, cancel=None):
        entered.set()
        assert release.wait(2)
        return {"ok": True, "code": "installed"}

    monkeypatch.setattr(api._modules, "install", blocking)
    first = decode(api.install_module("audio", _token(api, "install_module", "audio")))
    assert first["code"] == "task_started"
    assert entered.wait(1)
    second_token = _token(api, "install_module", "vision")
    second = decode(api.install_module("vision", second_token))
    assert second["code"] == "task_busy"
    release.set()
    assert decode(api.wait_task(first["task_id"]))["ok"] is True


def test_text_cannot_confirm_a_system_action_through_the_bridge(settings, monkeypatch):
    executed = []
    monkeypatch.setattr(
        "jarvis.actions.SafeActionExecutor.execute",
        lambda self, action: executed.append(action)
        or SimpleNamespace(ok=True, message="ok"),
    )
    api = DesktopApi(settings)
    proposed = decode(api.send_message("ouvre la calculatrice"))
    assert proposed["pending_action"] == "open_calculator"
    assert isinstance(proposed["confirmation_token"], str)
    reply = decode(api.send_message("confirmer"))
    assert reply["level"] == "warning"
    assert executed == []


def test_confirm_action_consumes_a_single_use_bound_token(settings, monkeypatch):
    executed = []
    monkeypatch.setattr(
        "jarvis.actions.SafeActionExecutor.execute",
        lambda self, action: executed.append(action)
        or SimpleNamespace(ok=True, message="Action envoyée."),
    )
    api = DesktopApi(settings)
    token = decode(api.send_message("éteins le pc"))["confirmation_token"]
    assert decode(api.confirm_action("shutdown", True))["code"] == "confirmation_required"
    assert decode(api.confirm_action("open_calculator", token))["code"] == "confirmation_required"
    assert decode(api.confirm_action("shutdown", token))["ok"] is True
    assert decode(api.confirm_action("shutdown", token))["code"] == "confirmation_required"
    assert executed == ["shutdown"]


def test_window_control_accepts_only_the_three_native_actions(settings):
    calls = []
    window = SimpleNamespace(
        maximized=False,
        minimize=lambda: calls.append("minimize"),
        maximize=lambda: calls.append("maximize"),
        restore=lambda: calls.append("restore"),
        destroy=lambda: calls.append("close"),
    )
    api = DesktopApi(settings)
    assert decode(api.window_control("minimize"))["code"] == "window_unavailable"
    api._attach_window(window)
    assert decode(api.window_control(""))["code"] == "unknown_action"
    assert decode(api.window_control("unknown"))["code"] == "unknown_action"
    assert decode(api.window_control("MINIMIZE"))["ok"] is True
    assert decode(api.window_control("maximize"))["ok"] is True
    window.maximized = True
    assert decode(api.window_control("maximize"))["ok"] is True
    assert decode(api.window_control("close"))["ok"] is True
    assert calls == ["minimize", "maximize", "restore", "close"]


def test_window_control_never_forwards_an_arbitrary_method(settings):
    class FakeWindow:
        def __getattr__(self, name):
            raise AssertionError(f"méthode non autorisée appelée : {name}")

    api = DesktopApi(settings)
    api._attach_window(FakeWindow())
    for action in ("destroy", "assistant.handle", "memory.path.unlink", "gui"):
        assert decode(api.window_control(action))["code"] == "unknown_action"


def test_cancelled_task_is_not_reported_as_success(settings, monkeypatch):
    api = DesktopApi(settings)

    def cooperative(key, confirmed, progress=None, cancel=None):
        while not cancel():
            pass
        return {"ok": False, "code": "cancelled", "message": "Installation annulée."}

    monkeypatch.setattr(api._modules, "install", cooperative)
    started = decode(api.install_module("audio", _token(api, "install_module", "audio")))
    assert decode(api.cancel_task(started["task_id"]))["code"] == "cancel_requested"
    final = decode(api.wait_task(started["task_id"]))
    assert final["status"] == "cancelled"
    assert final["result"]["ok"] is False


def test_mode_switch_also_updates_the_model_catalog(settings):
    api = DesktopApi(settings)
    assert api._models.online is False
    assert decode(api.set_mode(True))["mode"] == "online"
    assert api._models.online is True
    assert decode(api.set_mode(False))["mode"] == "offline"
    assert api._models.online is False


def test_offline_mode_blocks_remote_model_catalog_and_download(settings):
    api = DesktopApi(settings)
    api._models.base_url = "https://ollama.example.test"
    assert decode(api.set_mode(True))["mode"] == "online"
    assert decode(api.set_mode(False))["mode"] == "offline"
    assert decode(api.get_models())["ollama"] == []
    token = _token(api, "pull_model", "qwen2.5:3b")
    started = decode(api.pull_model("qwen2.5:3b", token))
    final = decode(api.wait_task(started["task_id"]))
    assert final["result"]["code"] == "remote_blocked"
    assert api._assistant.providers.config.model == settings.model


def test_configure_provider_refuses_url_characters(settings):
    api = DesktopApi(settings)
    result = decode(api.configure_provider("gemini", "x?a=1#", True))
    assert result["code"] == "invalid_model"
    assert api._assistant.providers.config.model == settings.model


def test_failed_download_body_is_not_announced_as_installed(settings, monkeypatch):
    api = DesktopApi(settings)

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return b'{"error":"modele introuvable"}'

    monkeypatch.setattr("jarvis.models.urlopen_allowed", lambda *a, **k: Response())
    token = _token(api, "pull_model", "qwen2.5:3b")
    started = decode(api.pull_model("qwen2.5:3b", token))
    final = decode(api.wait_task(started["task_id"]))
    assert final["result"]["code"] == "download_failed"
    assert api._assistant.providers.config.model == settings.model
