"""Compteurs d'actions, en mémoire, consistants et lisibles depuis l'UI."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from threading import Lock


@dataclass(frozen=True)
class ActionMetrics:
    total: int = 0
    successful: int = 0
    failed: int = 0
    last_action: str | None = None
    last_at: str | None = None


class Metrics:
    def __init__(self) -> None:
        self._lock = Lock()
        self._data = ActionMetrics()

    def record(self, action: str, success: bool) -> None:
        with self._lock:
            self._data = ActionMetrics(
                total=self._data.total + 1,
                successful=self._data.successful + int(success),
                failed=self._data.failed + int(not success),
                last_action=action,
                last_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            )

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            return asdict(self._data)
