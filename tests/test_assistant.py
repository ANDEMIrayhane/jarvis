from __future__ import annotations

import json

from jarvis.assistant import JarvisAssistant
from jarvis.events import EventBus
from jarvis.providers import ProviderRouter


def assistant_without_provider(settings, answer=None):
    bus = EventBus()
    providers = ProviderRouter(settings, bus=bus)
    providers.ask = lambda text, system: answer
    return JarvisAssistant(settings, bus=bus, providers=providers), bus


def test_local_commands_are_available(settings):
    assistant, _ = assistant_without_provider(settings)
    assert "Heure locale" in assistant.handle("/time").text
    assert "prêt" in assistant.handle("/help").text.lower()


def test_mode_switch_is_validated_and_persisted(settings):
    assistant, _ = assistant_without_provider(settings)
    assert assistant.handle("/mode n'importe quoi").level == "error"
    reply = assistant.handle("/mode online")
    assert reply.level == "success"
    assert assistant.providers.config.online is True
    assert assistant.memory.get_preference("mode") == "online"


def test_system_action_requires_confirmation(settings):
    assistant, _ = assistant_without_provider(settings)
    reply = assistant.handle("ouvre la calculatrice")
    assert reply.level == "warning"
    assert reply.pending_action == "open_calculator"
    assert assistant.pending_action == "open_calculator"


def test_cancel_confirmation_does_not_execute(settings):
    assistant, _ = assistant_without_provider(settings)
    assistant.handle("ouvre le bloc-notes")
    reply = assistant.handle("annuler")
    assert reply.level == "muted"
    assert assistant.pending_action is None
    assert assistant.metrics.snapshot()["total"] == 0


def test_confirmation_executes_and_records(settings, monkeypatch):
    assistant, _ = assistant_without_provider(settings)
    monkeypatch.setattr("jarvis.actions.platform.system", lambda: "Windows")
    monkeypatch.setattr("jarvis.actions.subprocess.Popen", lambda *a, **k: object())
    assistant.handle("ouvre la calculatrice")
    reply = assistant.handle("confirmer")
    assert reply.level == "success"
    assert assistant.metrics.snapshot()["successful"] == 1


def test_unknown_shell_text_is_not_executed(settings, monkeypatch):
    monkeypatch.setenv("JARVIS_DISABLE_OLLAMA", "1")
    assistant, _ = assistant_without_provider(settings)
    reply = assistant.handle("powershell Remove-Item important.txt")
    assert "Aucun fournisseur IA actif" in reply.text


def test_mission_is_a_plan_not_an_execution(settings):
    assistant, _ = assistant_without_provider(settings)
    reply = assistant.handle("organise mes fichiers puis prépare un rapport")
    assert reply.kind == "mission"
    assert "confirmation" in reply.text
    assert assistant.metrics.snapshot()["total"] == 0


def test_answer_is_available_when_provider_replies(settings):
    assistant, _ = assistant_without_provider(settings, answer="Bonjour, je suis là.")
    reply = assistant.handle("bonjour")
    assert reply.text == "Bonjour, je suis là."
    assert reply.level == "info"


def test_provider_exception_is_reported_without_an_invented_answer(settings):
    bus = EventBus()
    providers = ProviderRouter(settings, bus=bus)

    def explode(text, system):
        raise RuntimeError("secret-dans-la-trace")

    providers.ask = explode
    assistant = JarvisAssistant(settings, bus=bus, providers=providers)
    reply = assistant.handle("bonjour")
    assert reply.level == "error"
    assert "fournisseur" in reply.text.lower()
    events = bus.peek()
    assert any(event["kind"] == "provider:error" for event in events)
    assert "secret-dans-la-trace" not in json.dumps(events, ensure_ascii=False)
    assert any(
        event["kind"] == "assistant:done" and event["ok"] is False for event in events
    )


def test_presence_events_are_emitted(settings):
    assistant, bus = assistant_without_provider(settings)
    assistant.handle("bonjour")
    kinds = [event["kind"] for event in bus.peek()]
    assert "presence" in kinds
    assert any(event["value"] == "think" for event in bus.peek() if event["kind"] == "presence")
