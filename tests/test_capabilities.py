"""Garde-fous du chantier 6 : capacités réelles, annulations et états vérifiés."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
from threading import Event
import time

from jarvis.audit import AuditLog
from jarvis.bridge import DesktopApi
from jarvis.events import EventBus
from jarvis.hotkey import HotkeyManager
from jarvis.missions import MissionRunner
from jarvis.module_manager import ModuleManager
from jarvis.tasks import TaskRegistry
from jarvis.tools import LocalTools
from jarvis.vision import ScreenVision

ROOT = Path(__file__).resolve().parents[1]


def make_manager(tmp_path, bus=None):
    return ModuleManager(ROOT, state_file=tmp_path / "install-state.json", bus=bus)


def test_note_undo_is_bound_to_its_exact_write(tmp_path):
    tools = LocalTools(tmp_path)
    first = tools.note("première note")
    second = tools.note("deuxième note")
    assert tools.undo(first["undo"])["code"] == "undo_stale"
    assert "deuxième note" in (tmp_path / "notes.md").read_text(encoding="utf-8")

    assert tools.undo(second["undo"])["ok"] is True
    remaining = (tmp_path / "notes.md").read_text(encoding="utf-8")
    assert "première note" in remaining
    assert "deuxième note" not in remaining
    assert tools.undo(second["undo"])["code"] == "undo_stale"
    assert tools.undo("note:0")["code"] == "invalid_undo"


def test_failed_mission_undo_keeps_the_token_and_the_state(tmp_path):
    tools = LocalTools(tmp_path)
    mission = MissionRunner(tools, AuditLog(tmp_path / "audit.jsonl"))
    mission.start("Prépare une note pour demain")
    assert mission.next(True)["ok"] is True
    assert mission.snapshot()["index"] == 1

    real_undo = tools.undo
    tools.undo = lambda token: {"ok": False, "code": "nothing_to_undo", "message": "fichier absent"}
    failed = mission.undo()
    assert failed["ok"] is False
    assert mission.snapshot()["index"] == 1
    assert mission.snapshot()["steps"][0]["status"] == "done"
    tools.undo = real_undo
    assert mission.undo()["ok"] is True
    assert mission.snapshot()["index"] == 0


def test_new_mission_does_not_destroy_previous_reversible_writes(tmp_path):
    tools = LocalTools(tmp_path)
    mission = MissionRunner(tools, AuditLog(tmp_path / "audit.jsonl"))
    mission.start("Crée une note A")
    first_token = mission.next(True)["undo"]
    mission.start("Crée une note B")
    second_token = mission.next(True)["undo"]
    assert first_token != second_token
    assert mission.undo()["ok"] is True
    assert tools.undo(first_token)["ok"] is True


def test_mission_with_a_failed_step_is_never_announced_complete(tmp_path, monkeypatch):
    tools = LocalTools(tmp_path)
    bus = EventBus()
    mission = MissionRunner(tools, AuditLog(tmp_path / "audit.jsonl"), bus)
    mission.start("Prépare une tâche pour demain")
    monkeypatch.setattr(
        tools, "task_add", lambda text: {"ok": False, "code": "write_failed", "message": "échec réel"}
    )
    outcome = mission.next(True)
    assert outcome["ok"] is False
    assert mission.snapshot()["state"] == "failed"
    assert mission.next(True)["code"] == "mission_closed"
    events = [entry["event"] for entry in AuditLog(tmp_path / "audit.jsonl").list()]
    assert "mission_failed" in events
    assert "mission_completed" not in events
    assert bus.peek()


def test_cancel_emits_one_final_event_and_never_hides_a_verified_success():
    bus = EventBus()
    registry = TaskRegistry(bus)
    release = Event()

    def work(ctx):
        release.wait(3)
        return {"ok": True, "message": "Opération vérifiée."}

    started = registry.start("install_module", "audio", work)
    assert registry.cancel(started["id"])["code"] == "cancel_requested"
    assert [event for event in bus.peek() if event["kind"] == "task:cancelled"] == []
    release.set()
    final = registry.wait(started["id"], 5)
    assert final["status"] == "done"
    assert len([event for event in bus.peek() if event["kind"] == "task:done"]) == 1
    assert [event for event in bus.peek() if event["kind"] == "task:cancelled"] == []


def test_cancelled_work_fails_once_after_the_real_stop():
    bus = EventBus()
    registry = TaskRegistry(bus)
    release = Event()

    def work(ctx):
        release.wait(3)
        return {"ok": False, "code": "cancelled", "message": "Interrompu."}

    started = registry.start("install_module", "audio", work)
    registry.cancel(started["id"])
    release.set()
    final = registry.wait(started["id"], 5)
    assert final["status"] == "cancelled"
    assert len([event for event in bus.peek() if event["kind"] == "task:cancelled"]) == 1


def test_uninstall_returncode_zero_without_verification_is_not_a_success(tmp_path, monkeypatch):
    manager = make_manager(tmp_path)
    monkeypatch.setattr(manager, "_python_available", lambda name: True)
    monkeypatch.setattr(
        "jarvis.module_manager.subprocess.run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args=args[0], returncode=0, stdout="ok"),
    )
    result = manager.uninstall("hotkey", confirmed=True)
    assert result["ok"] is False
    assert result["code"] == "uninstall_unverified"
    assert "désinstallé et vérifié" not in result["message"]


def test_onboarding_failure_does_not_mark_the_manifest_done(tmp_path, monkeypatch):
    manager = make_manager(tmp_path)
    monkeypatch.setattr(manager, "_python_available", lambda name: True)
    monkeypatch.setattr(
        manager,
        "install",
        lambda key, confirmed, **kwargs: {"ok": False, "code": "install_failed", "message": "échec"},
    )
    result = manager.complete_onboarding(["audio"], confirmed=True)
    assert result["ok"] is False
    manifest = manager.manifest.snapshot()
    assert manifest["onboarding_done"] is False
    assert "audio" in manifest["selected"]


def test_cancelled_onboarding_is_not_marked_done(tmp_path, monkeypatch):
    manager = make_manager(tmp_path)
    monkeypatch.setattr(manager, "_python_available", lambda name: True)
    monkeypatch.setattr(
        manager,
        "install",
        lambda key, confirmed, **kwargs: {"ok": True, "code": "already_ready", "message": "prêt"},
    )
    calls = []

    def cancel():
        calls.append(1)
        return len(calls) >= 2

    result = manager.complete_onboarding(["audio"], confirmed=True, cancel=cancel)
    assert result["ok"] is False
    assert result["code"] == "onboarding_partial"
    assert "audio" in result["failed"]
    assert manager.manifest.snapshot()["onboarding_done"] is False


def test_profile_selection_is_normalized_before_execution(settings, monkeypatch):
    manager = ModuleManager(ROOT, state_file=settings.memory_file.parent / "install-state.json")
    assert manager.parse_selection("HOTKEY, Audio") == ["hotkey", "audio"]
    assert manager.verify(" HOTKEY ")["key"] == "hotkey"

    api = DesktopApi(settings)
    monkeypatch.setattr(
        api._modules,
        "install",
        lambda key, confirmed, **kwargs: {"ok": True, "code": "already_ready", "message": "prêt"},
    )
    decode = json.loads
    token = decode(api.request_confirmation("complete_onboarding", "HOTKEY"))["token"]
    started = decode(api.complete_onboarding("HOTKEY", token))
    final = decode(api.wait_task(started["task_id"]))
    assert final["result"]["ok"] is True
    assert "HOTKEY" not in final["result"]["selected"]


def _wait_for(predicate, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_vision_really_restarts_after_a_stop_and_never_reports_a_disabled_ocr():
    vision = ScreenVision(interval=0.05, capture=lambda: "texte OCR")
    vision.start()
    assert _wait_for(lambda: vision.snapshot()["enabled"] is True)
    assert vision.stop()["enabled"] is False
    vision.start()  # un arrêt suivi d'un redémarrage doit relancer le thread
    assert _wait_for(lambda: vision.snapshot()["enabled"] is True)
    assert vision.stop()["enabled"] is False
    time.sleep(0.15)
    assert vision.snapshot()["enabled"] is False


def test_vision_does_not_claim_to_be_active_without_dependencies(monkeypatch):
    vision = ScreenVision()
    monkeypatch.setattr(vision, "_dependencies", lambda: "Installe l'extra vision")
    state = vision.start()
    assert state["enabled"] is False
    assert "extra vision" in state["error"]


def test_hotkey_callback_is_inert_after_stop():
    bus = EventBus()
    captured = {}

    def register(combo, callback):
        captured["callback"] = callback
        return lambda: captured.__setitem__("unregistered", True)

    hotkey = HotkeyManager(bus, register=register)
    assert hotkey.start()["ok"] is True
    captured["callback"]()
    before = len(bus.peek())
    assert before >= 1
    assert hotkey.stop()["ok"] is True
    assert captured["unregistered"] is True
    captured["callback"]()
    after = [event for event in bus.peek() if event["kind"] == "hotkey:pressed"]
    assert len(after) == before
