from jarvis.assistant import JarvisAssistant


def test_local_time_command_is_available():
    reply = JarvisAssistant().handle("/time")
    assert "Heure locale" in reply.text


def test_system_action_requires_confirmation():
    assistant = JarvisAssistant()
    reply = assistant.handle("ouvre la calculatrice")
    assert reply.level == "warning"
    assert reply.pending_action == "open_calculator"
    assert assistant.pending_action == "open_calculator"


def test_cancel_confirmation_does_not_execute():
    assistant = JarvisAssistant()
    assistant.handle("ouvre le bloc-notes")
    reply = assistant.handle("annuler")
    assert reply.level == "muted"
    assert assistant.pending_action is None


def test_unknown_shell_text_is_not_executed(monkeypatch):
    monkeypatch.setenv("JARVIS_DISABLE_OLLAMA", "1")
    reply = JarvisAssistant().handle("powershell Remove-Item important.txt")
    assert "Aucun fournisseur IA actif" in reply.text
