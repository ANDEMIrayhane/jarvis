"""Journal d'audit local, en lecture seule depuis l'interface.

Chaque proposition, confirmation, annulation et résultat est écrit dans un
fichier JSONL sous le dossier de données de l'utilisateur. Les secrets sont
masqués avant écriture : le journal ne devient jamais un fichier sensible.
"""

from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import re
from threading import Lock
from typing import Any

_SECRET_PATTERNS = (
    re.compile(r"(?i)(api[_-]?key|token|password|secret)\s*[:=]\s*\S+"),
    re.compile(r"(?i)bearer\s+\S+"),
    re.compile(r"\bsk-(?:ant|or|proj)-[A-Za-z0-9_-]+"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{12,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{16,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
)
MAX_ENTRIES = 500


def redact(value: str) -> str:
    """Masque les formes de secrets les plus courantes dans un texte libre."""
    result = str(value)
    for pattern in _SECRET_PATTERNS:
        result = pattern.sub("[MASQUÉ]", result)
    return result


def default_data_dir() -> Path:
    return Path(os.getenv("APPDATA", str(Path.home()))) / "Jarvis"


class AuditLog:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else default_data_dir() / "audit.jsonl"
        self._lock = Lock()

    def record(self, event: str, detail: str = "", **context: Any) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "event": redact(event)[:80],
            "detail": redact(detail)[:500],
        }
        for key, value in context.items():
            value_text = redact(str(value))[:300]
            if any(hint in str(key).casefold() for hint in ("key", "token", "password", "secret")):
                value_text = "[MASQUÉ]"
            entry[str(key)] = value_text
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def list(self, limit: int = 50) -> list[dict[str, Any]]:
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
        except (FileNotFoundError, OSError, UnicodeDecodeError):
            return []
        entries: list[dict[str, Any]] = []
        for line in reversed(lines[-MAX_ENTRIES:]):
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                entries.append(value)
            if len(entries) >= limit:
                break
        return entries

    def snapshot(self, limit: int = 50) -> dict[str, Any]:
        return {"ok": True, "entries": self.list(limit), "count": len(self.list(MAX_ENTRIES))}
