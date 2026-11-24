"""Classification.simple / mission. Aucune exécution automatique."""

from __future__ import annotations

from dataclasses import dataclass


MISSION_MARKERS = (
    " puis ",
    "ensuite",
    "pour que",
    "organise",
    "compare",
    "prépare",
    "configure",
    "installe",
)
MISSION_WORD_COUNT = 14


@dataclass(frozen=True)
class ExecutionPlan:
    kind: str
    steps: tuple[str, ...]
    reason: str


class TaskPlanner:
    def classify(self, text: str) -> ExecutionPlan:
        value = text.strip()
        complex_task = len(value.split()) > MISSION_WORD_COUNT or any(
            marker in value.casefold() for marker in MISSION_MARKERS
        )
        if not complex_task:
            return ExecutionPlan(
                "simple",
                ("analyser la demande", "répondre ou proposer un outil"),
                "Demande courte et déterministe.",
            )
        return ExecutionPlan(
            "mission",
            (
                "clarifier l'objectif",
                "découper en étapes",
                "demander confirmation",
                "exécuter puis vérifier",
            ),
            "Plusieurs étapes ou effets possibles détectés.",
        )
