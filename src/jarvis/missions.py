"""Missions multi-étapes, exécutées une seule étape à la fois.

Une mission ne démarre aucune action automatiquement. Chaque étape demande
une confirmation distincte ; chaque écriture a une étape inverse. Le plan
reste limité à des outils locaux à contrat explicite.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import re
import uuid
from typing import Any, Callable

from .audit import AuditLog
from .tools import LocalTools

_ALLOWED_TOOLS = frozenset({"note", "task_add", "reminder", "calendar"})
_IN_MINUTES = re.compile(r"dans\s+(\d{1,3})\s+minutes?", re.IGNORECASE)
_AT_ISO = re.compile(r"\b(\d{4}-\d{2}-\d{2}T\d{2}:\d{2})\b")


class MissionRunner:
    def __init__(
        self,
        tools: LocalTools | None = None,
        audit: AuditLog | None = None,
        bus: Any | None = None,
    ) -> None:
        self.tools = tools or LocalTools()
        self.audit = audit or AuditLog()
        self.bus = bus
        self._mission: dict[str, Any] | None = None
        # (id de mission, jeton) : une mission ne peut annuler que ses propres
        # écritures, et un jeton reste disponible si l'annulation échoue.
        self._undo: list[tuple[str, str]] = []

    @staticmethod
    def _clean(text: str) -> str:
        return " ".join(str(text).strip().split())

    def _due(self, text: str) -> str | None:
        match = _AT_ISO.search(text)
        if match:
            return match.group(1)
        minutes = _IN_MINUTES.search(text)
        if minutes:
            return (datetime.now().astimezone() + timedelta(minutes=int(minutes.group(1)))).isoformat(
                timespec="minutes"
            )
        return None

    def _steps(self, text: str) -> list[dict[str, Any]]:
        value = self._clean(text)
        lowered = value.casefold()
        steps: list[dict[str, Any]] = []

        if any(word in lowered for word in ("note", "noter", "mémorise")):
            content = re.split(r"(?i)\b(?:note|noter|mémorise)\b\s*", value, maxsplit=1)[-1].strip(" :,-")
            steps.append({"label": "Écrire la note", "tool": "note", "args": {"text": content[:2000] or value}})
        if any(word in lowered for word in ("tâche", "tache", "à faire", "a faire")):
            content = re.split(r"(?i)\b(?:tâche|tache|à faire|a faire)\b\s*", value, maxsplit=1)[-1].strip(" :,-")
            steps.append({"label": "Ajouter la tâche", "tool": "task_add", "args": {"text": content[:500] or value}})
        if "rappel" in lowered:
            due = self._due(value)
            if due:
                content = re.split(r"(?i)\brappel\b\s*", value, maxsplit=1)[-1].strip(" :,-")
                steps.append(
                    {"label": "Créer le rappel", "tool": "reminder", "args": {"text": content[:500] or value, "due": due}}
                )
            else:
                steps.append({"label": "Préciser la date du rappel", "tool": None, "args": {}, "message": "Indique « dans N minutes » ou une date ISO."})
        if any(word in lowered for word in ("agenda", "rendez-vous", "rendez vous", "événement")):
            start = self._due(value)
            if start:
                title = re.split(r"(?i)\b(?:agenda|rendez-vous|rendez vous|événement)\b\s*", value, maxsplit=1)[-1].strip(" :,-")
                steps.append(
                    {"label": "Ajouter à l'agenda", "tool": "calendar", "args": {"title": title[:300] or value, "start": start}}
                )
            else:
                steps.append({"label": "Préciser la date de l'événement", "tool": None, "args": {}, "message": "Indique une date ISO (AAAA-MM-JJTHH:MM)."})

        if not steps:
            steps = [
                {"label": "Confirmer le périmètre de la mission", "tool": None, "args": {}},
                {"label": "Préparer les outils locaux nécessaires", "tool": None, "args": {}},
                {"label": "Vérifier le résultat avec vous", "tool": None, "args": {}},
            ]
        return [
            {
                "label": step["label"],
                "tool": step.get("tool"),
                "args": step.get("args", {}),
                "message": step.get("message", ""),
                "status": "pending",
            }
            for step in steps[:6]
        ]

    def start(self, text: str) -> dict[str, Any]:
        self._mission = {
            "id": uuid.uuid4().hex[:8],
            "text": self._clean(text)[:1000],
            "state": "running",
            "steps": self._steps(text),
            "index": 0,
        }
        # Les écritures réversibles de la mission précédente restent annulables
        # via `tool_undo` ; elles ne sont pas effacées silencieusement.
        self.audit.record("mission_started", self._mission["text"], mission=self._mission["id"])
        self._emit()
        return self.snapshot()

    def _finish(self, mission: dict[str, Any]) -> dict[str, Any]:
        """Clôt la mission : un échec d'étape interdit le succès global."""
        failed = [
            str(index + 1)
            for index, step in enumerate(mission["steps"])
            if step["status"] == "failed"
        ]
        mission["state"] = "failed" if failed else "done"
        self.audit.record(
            "mission_failed" if failed else "mission_completed",
            mission["text"],
            mission=mission["id"],
        )
        self._emit()
        if failed:
            return {
                "ok": False,
                "code": "mission_failed",
                "message": "Mission terminée avec des étapes en échec : " + ", ".join(failed) + ".",
                "mission": self.snapshot(),
            }
        return {"ok": True, "message": "Mission terminée.", "mission": self.snapshot()}

    def next(self, confirmed: bool = False) -> dict[str, Any]:
        mission = self._mission
        if not mission:
            return {"ok": False, "code": "no_mission", "message": "Aucune mission en cours."}
        if mission["state"] != "running":
            return {"ok": False, "code": "mission_closed", "message": "Cette mission est terminée ou annulée."}
        index = int(mission["index"])
        steps = mission["steps"]
        if index >= len(steps):
            return self._finish(mission)
        step = steps[index]
        if not confirmed:
            return {
                "ok": False,
                "code": "confirmation_required",
                "message": f"Confirmer l'étape {index + 1}/{len(steps)} : {step['label']} ?",
                "mission": self.snapshot(),
            }
        tool = step.get("tool")
        if tool and tool not in _ALLOWED_TOOLS:
            return {"ok": False, "code": "tool_refused", "message": "Outil non autorisé.", "mission": self.snapshot()}
        if tool:
            operation: Callable[..., dict[str, Any]] = getattr(self.tools, tool)
            outcome = operation(**step["args"])
        else:
            outcome = {"ok": True, "message": step.get("message") or "Étape préparée, aucun effet sur le poste."}
        step["status"] = "done" if outcome.get("ok") else "failed"
        step["result"] = outcome.get("message", "")
        if outcome.get("undo"):
            self._undo.append((str(mission["id"]), str(outcome["undo"])))
        mission["index"] = index + 1
        self.audit.record(
            "mission_step_" + step["status"],
            step["label"],
            mission=mission["id"],
            step=str(index + 1),
        )
        result = {
            "ok": bool(outcome.get("ok")),
            "message": outcome.get("message", "Étape terminée."),
            "mission": self.snapshot(),
            "undo": outcome.get("undo", ""),
        }
        if mission["index"] >= len(steps):
            finished = self._finish(mission)
            if not finished["ok"]:
                result.update({"ok": False, "code": "mission_failed", "message": finished["message"]})
            result["mission"] = self.snapshot()
        return result

    def undo(self) -> dict[str, Any]:
        mission = self._mission
        if not mission:
            return {"ok": False, "code": "no_mission", "message": "Aucune mission en cours."}
        own = [item for item in self._undo if item[0] == mission["id"]]
        if not own:
            return {"ok": False, "code": "nothing_to_undo", "message": "Aucune étape réversible à annuler."}
        mission_id, token = own[-1]
        outcome = self.tools.undo(token)
        if not outcome.get("ok"):
            # Le jeton reste disponible : l'état de la mission ne doit pas
            # prétendre qu'une écriture encore présente a été annulée.
            self.audit.record("mission_undo_failed", token, mission=mission_id)
            return {
                "ok": False,
                "code": outcome.get("code", "undo_failed"),
                "message": outcome.get("message", "Annulation impossible."),
                "mission": self.snapshot(),
            }
        self._undo.remove((mission_id, token))
        if mission["state"] != "cancelled":
            mission["state"] = "running"
        mission["index"] = max(0, int(mission["index"]) - 1)
        if mission["index"] < len(mission["steps"]):
            mission["steps"][mission["index"]]["status"] = "undone"
        self.audit.record("mission_undo", token, mission=mission_id)
        self._emit()
        return {"ok": True, "message": outcome.get("message", ""), "mission": self.snapshot()}

    def cancel(self) -> dict[str, Any]:
        if not self._mission:
            return {"ok": False, "code": "no_mission", "message": "Aucune mission en cours."}
        self._mission["state"] = "cancelled"
        self.audit.record("mission_cancelled", self._mission["text"], mission=self._mission["id"])
        self._emit()
        return {"ok": True, "message": "Mission annulée. Les étapes déjà effectuées restent en place.", "mission": self.snapshot()}

    def snapshot(self) -> dict[str, Any]:
        if not self._mission:
            return {"id": None, "state": "idle", "steps": [], "index": 0, "text": ""}
        return {
            "id": self._mission["id"],
            "state": self._mission["state"],
            "steps": [dict(step) for step in self._mission["steps"]],
            "index": int(self._mission["index"]),
            "text": self._mission["text"],
        }

    def _emit(self) -> None:
        if self.bus:
            self.bus.emit("mission:update", mission=self.snapshot())
