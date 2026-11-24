"""Bus d'événements interne, thread-safe.

Le backend émet des changements d'état (écoute, réflexion, parole, vision,
erreur). Le pont Desktop expose un filetage de ces événements que l'UI vient
consulter : les états affichés ne sont plus simulés côté navigateur.
"""

from __future__ import annotations

from collections import deque
from threading import Lock
from time import time
from typing import Any


class EventBus:
    """File d'événements bornée, consommable par plusieurs lecteurs."""

    MAX_EVENTS = 200

    def __init__(self) -> None:
        self._events: deque[dict[str, Any]] = deque(maxlen=self.MAX_EVENTS)
        self._lock = Lock()
        self._sequence = 0

    def emit(self, kind: str, **payload: Any) -> None:
        with self._lock:
            self._sequence += 1
            self._events.append(
                {
                    "id": self._sequence,
                    "kind": kind,
                    "at": time(),
                    **payload,
                }
            )

    def drain(self) -> list[dict[str, Any]]:
        """Renvoie et vide les événements en attente."""
        with self._lock:
            events = list(self._events)
            self._events.clear()
        return events

    def peek(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._events)


def state(bus: EventBus, value: str) -> None:
    """Raccourci pour les changements d'état de presence."""
    bus.emit("presence", value=value)
