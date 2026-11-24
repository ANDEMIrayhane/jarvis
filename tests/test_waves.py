"""Contrats des vagues 1 et 2 : streaming, audit, outils, missions, VAD."""

from __future__ import annotations

import json

from jarvis.assistant import JarvisAssistant
from jarvis.audio import BargeInDetector, VoiceGate, audio_level
from jarvis.audit import AuditLog
from jarvis.bridge import DesktopApi
from jarvis.events import EventBus
from jarvis.hotkey import HotkeyManager
from jarvis.missions import MissionRunner
from jarvis.providers import ProviderRouter
from jarvis.tools import LocalTools


def decode(raw):
    assert isinstance(raw, str)
    return json.loads(raw)


def test_audit_masks_secrets_and_keeps_order(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    log.record("action_proposed", "confirmer", api_key="not-printed")
    log.record("action_confirmed", "ouvrir calculatrice")
    entries = log.list()
    assert len(entries) == 2
    assert entries[0]["event"] == "action_confirmed"
    assert "not-printed" not in json.dumps(entries, ensure_ascii=False)


def test_local_tools_are_reversible(tmp_path):
    tools = LocalTools(tmp_path)
    note = tools.note("Acheter du pain")
    assert note["ok"] is True
    assert "Acheter du pain" in (tmp_path / "notes.md").read_text(encoding="utf-8")
    assert tools.undo(note["undo"])["ok"] is True
    assert "Acheter du pain" not in (tmp_path / "notes.md").read_text(encoding="utf-8")

    task = tools.task_add("Appeler tante")
    assert tools.task_list()["tasks"][0]["text"] == "Appeler tante"
    assert tools.task_done(task["id"])["ok"] is True
    assert tools.undo("task_done:" + task["id"])["ok"] is True
    assert tools.task_list()["tasks"][0]["done"] is False

    reminder = tools.reminder("Pharmacie", "2026-11-25T10:30")
    assert reminder["ok"] is True
    assert tools.undo(reminder["undo"])["ok"] is True
    assert tools.reminder("Pharmacie", "pas-une-date")["ok"] is False


def test_calendar_and_search_are_local(tmp_path):
    tools = LocalTools(tmp_path)
    (tmp_path / "dossier").mkdir()
    (tmp_path / "dossier" / "rapport.txt").write_text("Rapport annuel Cotonou", encoding="utf-8")
    found = tools.search(str(tmp_path / "dossier"), "cotonou")
    assert found["ok"] is True
    assert found["matches"][0]["path"] == "rapport.txt"
    assert tools.search(str(tmp_path / "inconnu"), "test")["ok"] is False

    event = tools.calendar("Vétérinaire", "2026-11-25T10:30", 45)
    exported = tools.export_calendar()
    assert event["ok"] is True
    assert "SUMMARY:Vétérinaire" in (tmp_path / "agenda.ics").read_text(encoding="utf-8")
    assert exported["events"] == 1
    assert tools.undo(event["undo"])["ok"] is True


def test_mission_requires_a_distinct_confirmation(tmp_path):
    tools = LocalTools(tmp_path)
    audit = AuditLog(tmp_path / "audit.jsonl")
    bus = EventBus()
    mission = MissionRunner(tools, audit, bus)
    snapshot = mission.start("Prépare une note et une tâche pour demain")
    assert snapshot["state"] == "running"
    assert len(snapshot["steps"]) >= 2
    assert tools.note("rien")["ok"] is True  # note témoin, non liée à la mission

    refused = mission.next(False)
    assert refused["ok"] is False
    assert refused["code"] == "confirmation_required"
    accepted = mission.next(True)
    assert accepted["ok"] is True
    assert mission.undo()["ok"] is True
    assert mission.snapshot()["index"] == 0
    assert mission.cancel()["ok"] is True
    assert any(item["kind"] == "mission:update" for item in bus.peek())


def test_voice_gate_and_barge_in_are_deterministic():
    gate = VoiceGate(threshold=0.05, hangover=0.2, min_seconds=0.1, max_seconds=2)
    assert gate.feed(0.2, 0.0) is False
    assert gate.feed(0.2, 0.3) is False
    assert gate.feed(0.0, 0.6) is True
    assert audio_level([0.5, -0.5]) == 0.5

    detector = BargeInDetector(threshold=0.05, hits=2)
    assert detector.feed(0.01) is False
    assert detector.feed(0.1) is False
    assert detector.feed(0.1) is True


def test_ollama_stream_emits_tokens(settings, monkeypatch):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def __iter__(self):
            return iter(
                [
                    b'{"message":{"content":"Bon"},"done":false}\n',
                    b'{"message":{"content":"jour."},"done":false}\n',
                    b'{"done":true}\n',
                ]
            )

    monkeypatch.setattr("jarvis.providers.request.urlopen", lambda *a, **k: FakeResponse())
    router = ProviderRouter(settings)
    tokens: list[str] = []
    router.on_token = tokens.append
    answer = router.ask("bonjour", "systeme")
    assert answer == "Bonjour."
    assert tokens == ["Bon", "jour."]


def test_hotkey_is_opt_in_and_structured(settings):
    bus = EventBus()
    registered = {}
    manager = HotkeyManager(bus, register=lambda combo, fn: registered.update(combo=combo, fn=fn))
    assert manager.snapshot()["active"] is False
    assert manager.start()["ok"] is True
    registered["fn"]()
    assert any(item["kind"] == "hotkey:pressed" for item in bus.peek())
    assert manager.stop()["ok"] is True


def test_assistant_exposes_tools_and_mission(settings):
    assistant = JarvisAssistant(settings)
    assert assistant.handle("/note Acheter du lait").level == "success"
    assert assistant.handle("/tache Appeler le médecin").level == "success"
    assert "Appeler le médecin" in assistant.handle("/tasks").text
    mission = assistant.handle("Prépare une note puis une tâche")
    assert mission.kind == "mission"
    assert mission.mission is not None
    assert assistant.handle("/mission next").kind == "mission"
    assert assistant.handle("/mission undo").kind == "mission"
    assert assistant.handle("/mission cancel").kind == "mission"
    assert assistant.audit.list()[0]["event"].startswith("mission")


def test_bridge_new_methods_return_json(settings):
    api = DesktopApi(settings)
    names = (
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
    arguments = {
        "pull_model": ("qwen2.5:3b", False),
        "set_model": ("qwen2.5:3b",),
        "set_voice": (str(settings.memory_file.parent / "voice.onnx"),),
        "set_vad": (False,),
        "tool_action": ("note", "texte de test"),
        "tool_undo": ("note:0",),
        "mission_next": (False,),
    }
    for name in names:
        result = decode(getattr(api, name)(*arguments.get(name, ())))
        assert isinstance(result, dict), name

    dashboard = decode(api.get_dashboard())
    assert "mission" in dashboard
    assert "tools" in dashboard
    assert "history_count" in dashboard
