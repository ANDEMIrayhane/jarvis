"""Actions Windows autorisées : liste fermée, jamais de shell construit depuis le texte."""

from __future__ import annotations

from dataclasses import dataclass
import platform
import subprocess

from .metrics import Metrics


@dataclass(frozen=True)
class ActionOutcome:
    ok: bool
    message: str
    action: str


CATALOG: dict[str, str] = {
    "open_calculator": "Ouvrir la calculatrice",
    "open_notepad": "Ouvrir le bloc-notes",
    "open_browser": "Ouvrir le navigateur par défaut",
    "lock_workstation": "Verrouiller Windows",
    "shutdown": "Éteindre Windows après un délai",
    "cancel_shutdown": "Annuler l'arrêt de Windows",
}

# Commandes natives, avec arguments fixes. Aucune interpolation de l'utilisateur.
_COMMANDS: dict[str, list[str]] = {
    "open_calculator": ["calc.exe"],
    "open_notepad": ["notepad.exe"],
    "open_browser": ["cmd.exe", "/c", "start", "", "https://www.google.com"],
    "lock_workstation": ["rundll32.exe", "user32.dll,LockWorkStation"],
    "shutdown": ["shutdown.exe", "/s", "/t", "30"],
    "cancel_shutdown": ["shutdown.exe", "/a"],
}


class SafeActionExecutor:
    def __init__(self, metrics: Metrics | None = None) -> None:
        self.metrics = metrics or Metrics()

    @staticmethod
    def known(action: str) -> bool:
        return action in CATALOG

    def execute(self, action: str) -> ActionOutcome:
        if not self.known(action):
            outcome = ActionOutcome(False, "Action refusée : elle n'est pas dans la liste autorisée.", action)
        elif platform.system() != "Windows":
            outcome = ActionOutcome(False, "Cette action est réservée à Windows.", action)
        else:
            command = _COMMANDS[action]
            try:
                subprocess.Popen(command, close_fds=True)
            except OSError:
                outcome = ActionOutcome(False, "Impossible de lancer cette action sur le système.", action)
            else:
                outcome = ActionOutcome(True, f"{CATALOG[action]} : commande envoyée.", action)
        self.metrics.record(action, outcome.ok)
        return outcome

    def cancel_shutdown(self) -> ActionOutcome:
        return self.execute("cancel_shutdown")
