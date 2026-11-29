from __future__ import annotations

import json

from jarvis.assistant import JarvisAssistant
from jarvis.confirmations import ConfirmationRegistry
from jarvis.memory import MemoryStore
from jarvis.events import EventBus
from jarvis.providers import ProviderRouter


def assistant_without_provider(settings, answer=None):
    bus = EventBus()
    providers = ProviderRouter(settings, bus=bus)
    providers.ask = lambda text, system: answer
    return (
        JarvisAssistant(
            settings, bus=bus, providers=providers, allow_text_confirmation=True
        ),
        bus,
    )


def desktop_assistant(settings):
    """Mode bureau : le texte du pont ne prouve aucun geste humain."""
    bus = EventBus()
    providers = ProviderRouter(settings, bus=bus)
    providers.ask = lambda text, system: None
    registry = ConfirmationRegistry()
    return (
        JarvisAssistant(
            settings,
            bus=bus,
            providers=providers,
            confirmations=registry,
            allow_text_confirmation=False,
        ),
        registry,
    )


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


def test_text_confirmation_is_refused_in_desktop_mode(settings, monkeypatch):
    monkeypatch.setattr("jarvis.actions.platform.system", lambda: "Windows")
    monkeypatch.setattr("jarvis.actions.subprocess.Popen", lambda *a, **k: object())
    assistant, _ = desktop_assistant(settings)
    proposed = assistant.handle("éteins le pc")
    assert proposed.pending_action == "shutdown"
    assert proposed.confirmation_token
    reply = assistant.handle("oui")
    assert reply.level == "warning"
    assert assistant.pending_action == "shutdown"
    assert assistant.metrics.snapshot()["total"] == 0


def test_other_turn_discards_a_stale_proposal(settings):
    assistant, _ = assistant_without_provider(settings)
    assistant.handle("ouvre la calculatrice")
    assistant.handle("bonjour")
    assert assistant.pending_action is None
    assert assistant.handle("confirmer").text == "Aucune action en attente."


def test_expired_proposal_is_not_confirmable(settings, monkeypatch):
    monkeypatch.setattr("jarvis.actions.platform.system", lambda: "Windows")
    monkeypatch.setattr("jarvis.actions.subprocess.Popen", lambda *a, **k: object())
    assistant, _ = assistant_without_provider(settings)
    assistant.handle("ouvre la calculatrice")
    assistant._pending_since -= 121
    assert assistant.handle("confirmer").text == "Aucune action en attente."
    assert assistant.metrics.snapshot()["total"] == 0


def test_cancel_shutdown_is_a_confirmed_action(settings, monkeypatch):
    calls = []
    monkeypatch.setattr(
        "jarvis.actions.SafeActionExecutor.execute",
        lambda self, action: calls.append(action) or type("Outcome", (), {"ok": True, "message": "ok"})(),
    )
    assistant, _ = assistant_without_provider(settings)
    proposed = assistant.handle("annule l'arrêt")
    assert proposed.pending_action == "cancel_shutdown"
    assert calls == []
    assistant.handle("confirmer")
    assert calls == ["cancel_shutdown"]


def test_mission_next_text_cannot_execute_in_desktop_mode(settings):
    assistant, _ = desktop_assistant(settings)
    assistant.handle("organise mes fichiers puis prépare un rapport")
    reply = assistant.handle("/mission next")
    assert "bouton" in reply.text
    assert assistant.missions.snapshot()["steps"][0]["status"] == "pending"


def test_direct_assistant_does_not_accept_text_confirmation(settings):
    assistant = JarvisAssistant(settings, providers=ProviderRouter(settings))
    assistant.handle("ouvre la calculatrice")
    reply = assistant.handle("oui")
    assert reply.level == "warning"
    assert "bouton" in reply.text
    assert assistant.metrics.snapshot()["successful"] == 0


def test_stored_mode_is_applied_on_startup(settings):
    memory = MemoryStore(settings.memory_file)
    assert memory.set_preference("mode", "online") is True
    assistant = JarvisAssistant(settings, memory=memory, providers=ProviderRouter(settings))
    assert assistant.providers.config.online is True


def test_interrupted_stream_reaches_the_ui_as_an_error(settings, monkeypatch):
    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def __iter__(self):
            yield b'{"message":{"content":"Bon"}}\n'
            raise OSError("flux coupé")

    monkeypatch.setattr("jarvis.providers.urlopen_allowed", lambda *a, **k: Stream())
    bus = EventBus()
    assistant = JarvisAssistant(settings, bus=bus, providers=ProviderRouter(settings, bus=bus))
    reply = assistant.handle("bonjour")
    assert reply.level == "error"
    assert "Aucune réponse n'a été inventée" in reply.text
    events = bus.peek()
    assert any(event["kind"] == "provider:error" for event in events)
    assert any(event["kind"] == "assistant:done" and event["ok"] is False for event in events)
    assert any(
        event["kind"] == "assistant:token" and event["text"] == "Bon" for event in events
    )
