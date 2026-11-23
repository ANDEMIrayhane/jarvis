from __future__ import annotations

from dataclasses import dataclass
import platform
import subprocess

from .metrics import Metrics


@dataclass(frozen=True)
class ActionOutcome:
    ok: bool
    message: str


class SafeActionExecutor:
    """Actions explicites uniquement : jamais de shell construit depuis le texte utilisateur."""

    CATALOG = {
        "open_calculator": "Ouvrir la calculatrice",
        "open_notepad": "Ouvrir le bloc-notes",
        "open_browser": "Ouvrir le navigateur par défaut",
        "lock_workstation": "Verrouiller Windows",
        "shutdown": "Éteindre Windows après délai",
        "cancel_shutdown": "Annuler l’arrêt de Windows",
    }

    def __init__(self, metrics: Metrics | None = None) -> None:
        self.metrics = metrics or Metrics()

    def execute(self, action: str) -> ActionOutcome:
        if action not in self.CATALOG:
            outcome = ActionOutcome(False, "Action refusée : elle n’est pas dans la liste autorisée.")
        elif platform.system() != "Windows":
            outcome = ActionOutcome(False, "Cette action est réservée à Windows.")
        elif action == "open_calculator":
            subprocess.Popen(["calc.exe"], close_fds=True); outcome = ActionOutcome(True, "Calculatrice ouverte.")
        elif action == "open_notepad":
            subprocess.Popen(["notepad.exe"], close_fds=True); outcome = ActionOutcome(True, "Bloc-notes ouvert.")
        elif action == "open_browser":
            subprocess.Popen(["cmd.exe", "/c", "start", "", "https://www.google.com"], close_fds=True); outcome = ActionOutcome(True, "Navigateur ouvert.")
        elif action == "lock_workstation":
            subprocess.Popen(["rundll32.exe", "user32.dll,LockWorkStation"], close_fds=True); outcome = ActionOutcome(True, "Session Windows verrouillée.")
        elif action == "shutdown":
            subprocess.Popen(["shutdown.exe", "/s", "/t", "30"], close_fds=True); outcome = ActionOutcome(True, "Arrêt de Windows programmé dans 30 secondes.")
        else:
            subprocess.Popen(["shutdown.exe", "/a"], close_fds=True); outcome = ActionOutcome(True, "Arrêt de Windows annulé.")
        self.metrics.record(action, outcome.ok)
        return outcome

    def cancel_shutdown(self) -> ActionOutcome:
        return self.execute("cancel_shutdown")
