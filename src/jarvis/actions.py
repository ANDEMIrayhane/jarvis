from __future__ import annotations

from dataclasses import dataclass
import os
import platform
import subprocess


@dataclass(frozen=True)
class ActionOutcome:
    ok: bool
    message: str


class SafeActionExecutor:
    """Actions explicites uniquement : jamais de shell construit depuis le texte utilisateur."""

    def execute(self, action: str) -> ActionOutcome:
        if action == "open_calculator":
            if platform.system() != "Windows":
                return ActionOutcome(False, "Cette action est réservée à Windows.")
            subprocess.Popen(["calc.exe"], close_fds=True)
            return ActionOutcome(True, "Calculatrice ouverte.")
        if action == "open_notepad":
            if platform.system() != "Windows":
                return ActionOutcome(False, "Cette action est réservée à Windows.")
            subprocess.Popen(["notepad.exe"], close_fds=True)
            return ActionOutcome(True, "Bloc-notes ouvert.")
        if action == "shutdown":
            if platform.system() != "Windows":
                return ActionOutcome(False, "L’arrêt contrôlé est réservé à Windows.")
            subprocess.Popen(["shutdown.exe", "/s", "/t", "30"], close_fds=True)
            return ActionOutcome(True, "Arrêt de Windows programmé dans 30 secondes.")
        return ActionOutcome(False, "Action refusée : elle n’est pas dans la liste autorisée.")

    @staticmethod
    def cancel_shutdown() -> ActionOutcome:
        if platform.system() != "Windows":
            return ActionOutcome(False, "Cette action est réservée à Windows.")
        subprocess.Popen(["shutdown.exe", "/a"], close_fds=True)
        return ActionOutcome(True, "Arrêt de Windows annulé.")
