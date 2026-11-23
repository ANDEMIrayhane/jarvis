from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ExecutionPlan:
    kind: str
    steps: tuple[str, ...]
    reason: str
    ai_background: bool


class TaskPlanner:
    def classify(self, text: str, online_ai: bool = False) -> ExecutionPlan:
        value=text.strip()
        mission_markers=(" puis ", "ensuite", "pour que", "organise", "compare", "prépare", "configure", "installe")
        complex_task=len(value.split())>14 or any(marker in value.lower() for marker in mission_markers)
        if not complex_task:
            return ExecutionPlan("simple", ("analyser la demande", "répondre ou appeler un outil"), "Demande courte et déterministe.", online_ai)
        return ExecutionPlan("mission", ("clarifier l’objectif", "découper en étapes", "demander confirmation", "exécuter et vérifier"), "Plusieurs étapes ou effets possibles détectés.", online_ai)
