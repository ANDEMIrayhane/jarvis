"""Contrat de sécurité du pont Python ↔ JavaScript.

Ces tests ne se contentent pas d'appeler `DesktopApi` : ils utilisent le vrai
`js_bridge_call()` de pywebview 5.x, c'est-à-dire la fonction qui reçoit
effectivement les appels émis par la page. Un test qui ne vérifie que
`DesktopApi` ne prouve rien sur ce que le navigateur peut atteindre.
"""

from __future__ import annotations

import inspect
import threading

import pytest

from jarvis.bridge import PUBLIC_METHODS, DesktopApi, build_bridge

webview_util = pytest.importorskip("webview.util")


class FakeWindow:
    """Fenêtre minimale attendue par `js_bridge_call`."""

    def __init__(self, functions):
        self._js_api = None
        self._functions = dict(functions)
        self.calls: list[str] = []
        self.done = threading.Event()

    def evaluate_js(self, code: str) -> None:
        self.calls.append(code)
        self.done.set()


def test_surface_is_exactly_the_allowlist(settings):
    bridge = build_bridge(DesktopApi(settings))
    assert tuple(bridge) == PUBLIC_METHODS
    assert len(bridge) == len(set(PUBLIC_METHODS))
    for name, function in bridge.items():
        assert "." not in name
        assert function.__name__ == name
        assert not hasattr(function, "__self__"), name
        spec = inspect.getfullargspec(function)
        assert spec.varargs is None, name
        assert spec.varkw is None, name


def test_controller_has_no_public_data_attribute(settings):
    """Aucun objet interne ne doit être joignable par `dir()`/`getattr()`."""
    api = DesktopApi(settings)
    public = {name for name in dir(api) if not name.startswith("_")}
    for name in public:
        assert callable(getattr(api, name)), name
    assert public <= set(PUBLIC_METHODS) | {"wait_task", "shutdown"}


@pytest.mark.parametrize(
    "name",
    [
        "assistant.handle",
        "assistant.actions.execute",
        "assistant.missions.next",
        "assistant.providers.credentials.get",
        "modules.install",
        "modules.uninstall",
        "models.pull_ollama",
        "Path.read_text",
        "Path.write_text",
        "Path.unlink",
        "_assistant",
        "_modules",
        "_models",
        "send_message.__globals__",
        "send_message.__closure__",
        "send_message.extra",
    ],
)
def test_nested_paths_are_not_dispatchable(settings, name):
    api = DesktopApi(settings)
    window = FakeWindow(build_bridge(api))
    webview_util.js_bridge_call(window, name, ["x"], "1")
    assert window.calls == [], f"{name} a été exécuté par le pont"


def test_allowlisted_method_is_really_dispatched(settings):
    api = DesktopApi(settings)
    window = FakeWindow(build_bridge(api))
    webview_util.js_bridge_call(window, "get_dashboard", [], "1")
    assert window.done.wait(2), "le pont n'a pas répondu"
    assert "system" in window.calls[-1]


def test_incomplete_controller_is_refused():
    class Partial:
        pass

    with pytest.raises(TypeError):
        build_bridge(Partial())  # type: ignore[arg-type]
