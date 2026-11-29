"""Suivi des opérations longues lancées depuis le pont Python.

Une installation pip ou un téléchargement Ollama peut durer plusieurs minutes.
Le pont ne doit ni bloquer les autres appels, ni annoncer un succès avant la
vérification réelle : chaque opération devient une tâche dont l'état est lu par
l'interface (`get_tasks`) et dont la progression est diffusée sur le bus.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import count
import logging
from threading import Event, Lock, Thread
from time import monotonic
from typing import Any, Callable

from .events import EventBus

LOG = logging.getLogger("jarvis.tasks")

MAX_TASKS = 24


@dataclass(frozen=True)
class TaskContext:
    """Remis à l'opération : progression et annulation coopérative."""

    id: str
    _registry: Any = field(repr=False)

    def progress(self, message: str) -> None:
        self._registry._progress(self.id, str(message)[:300])

    @property
    def cancelled(self) -> bool:
        return self._registry._is_cancelled(self.id)


class TaskRegistry:
    def __init__(self, bus: EventBus | None = None) -> None:
        self.bus = bus or EventBus()
        self._lock = Lock()
        self._tasks: dict[str, dict[str, Any]] = {}
        self._done: dict[str, Event] = {}
        self._cancelled: dict[str, Event] = {}
        self._ids = count(1)

    def start(
        self,
        kind: str,
        target: str,
        work: Callable[[TaskContext], dict[str, Any]],
    ) -> dict[str, Any]:
        task_id = f"t{next(self._ids)}"
        entry: dict[str, Any] = {
            "id": task_id,
            "kind": kind,
            "target": target,
            "status": "running",
            "message": "Démarrage…",
            "result": None,
            "started_at": round(monotonic(), 3),
            "finished_at": None,
        }
        with self._lock:
            self._tasks[task_id] = entry
            self._done[task_id] = Event()
            self._cancelled[task_id] = Event()
            self._prune()
        self.bus.emit(
            "task:started", task_id=task_id, value=kind, ok=True, message=entry["message"]
        )
        Thread(
            target=self._run,
            args=(task_id, work),
            name=f"jarvis-task-{task_id}",
            daemon=True,
        ).start()
        return dict(entry)

    def _run(
        self, task_id: str, work: Callable[[TaskContext], dict[str, Any]]
    ) -> None:
        try:
            result = work(TaskContext(task_id, self))
            if not isinstance(result, dict):
                result = {
                    "ok": False,
                    "code": "invalid_result",
                    "message": "Résultat de tâche inattendu.",
                }
        except Exception as exc:  # aucune traceback dans l'interface
            LOG.error("Tâche %s : %s", task_id, type(exc).__name__)
            result = {
                "ok": False,
                "code": "task_error",
                "message": "La tâche a échoué. L'interface reste utilisable.",
            }
        with self._lock:
            entry = self._tasks.get(task_id)
            if entry is None:
                return
            cancelled = self._cancelled[task_id].is_set()
            entry["result"] = result
            entry["finished_at"] = round(monotonic(), 3)
            # Une annulation demandée ne peut pas masquer un résultat vérifié :
            # c'est le travail réellement terminé qui fait foi.
            verified_success = bool(result.get("ok"))
            if verified_success:
                entry["status"] = "done"
            else:
                entry["status"] = "cancelled" if cancelled else "failed"
            entry["message"] = str(result.get("message") or entry["message"])
            snapshot = dict(entry)
        kind = {
            "done": "task:done",
            "failed": "task:failed",
            "cancelled": "task:cancelled",
        }[snapshot["status"]]
        self.bus.emit(
            kind,
            task_id=task_id,
            value=snapshot["kind"],
            ok=snapshot["status"] == "done",
            message=snapshot["message"],
        )
        self._done[task_id].set()

    def _progress(self, task_id: str, message: str) -> None:
        with self._lock:
            entry = self._tasks.get(task_id)
            if entry is None or entry["status"] not in {"running", "cancelling"}:
                return
            entry["message"] = message
            snapshot = dict(entry)
        self.bus.emit(
            "task:progress",
            task_id=task_id,
            value=snapshot["kind"],
            ok=True,
            message=message,
        )

    def _is_cancelled(self, task_id: str) -> bool:
        with self._lock:
            event = self._cancelled.get(task_id)
            return bool(event and event.is_set())

    def has_running(self) -> bool:
        with self._lock:
            return any(
                item["status"] in {"running", "cancelling"}
                for item in self._tasks.values()
            )

    def cancel(self, task_id: str) -> dict[str, Any]:
        with self._lock:
            event = self._cancelled.get(task_id)
            entry = self._tasks.get(task_id)
            if event is None or entry is None or entry["status"] != "running":
                return {
                    "ok": False,
                    "code": "task_not_running",
                    "message": "Tâche inconnue ou déjà terminée.",
                }
            event.set()
            entry["status"] = "cancelling"
            entry["message"] = "Annulation demandée…"
            snapshot = dict(entry)
        # L'événement final est émis une seule fois par `_run()`, après
        # l'arrêt réel : l'interface ne ferme pas ses modales trop tôt.
        return {
            "ok": True,
            "code": "cancel_requested",
            "message": "Annulation demandée ; la vérification reste faite avant tout rapport.",
            "task": snapshot,
        }

    def get(self, task_id: str) -> dict[str, Any] | None:
        with self._lock:
            entry = self._tasks.get(task_id)
            return dict(entry) if entry else None

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            tasks = [dict(item) for item in self._tasks.values()][-MAX_TASKS:]
        return {"ok": True, "tasks": tasks}

    def wait(self, task_id: str, timeout: float = 30.0) -> dict[str, Any] | None:
        """Attend la fin d'une tâche : usage diagnostic et tests, pas l'UI."""
        with self._lock:
            event = self._done.get(task_id)
        if event is None:
            return None
        event.wait(max(0.0, timeout))
        return self.get(task_id)

    def _prune(self) -> None:
        finished = [
            key for key, item in self._tasks.items() if item["finished_at"] is not None
        ]
        while len(self._tasks) > MAX_TASKS and finished:
            key = finished.pop(0)
            self._tasks.pop(key, None)
            self._done.pop(key, None)
            self._cancelled.pop(key, None)
