"""Mémoire locale JSON : préférences et faits validés par l'utilisateur.

Écriture atomique, aucun secret n'est accepté ici. Une écriture qui échoue ne
modifie pas l'état en mémoire : le frontend ne peut pas afficher comme mémorisé
un fait qui n'a pas été persisté.
"""

from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path
import re
from threading import Lock
from typing import Any, Callable
from uuid import uuid4

MAX_FACTS = 100
_SECRET_HINTS = ("api_key", "token", "password", "secret", "bearer")
_SECRET_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"sk-(?:ant|or|proj)-[A-Za-z0-9_-]+",
        r"sk-[A-Za-z0-9_-]{12,}",
        r"gh[pousr]_[A-Za-z0-9]{16,}",
        r"AKIA[0-9A-Z]{16}",
        r"\beyJ[A-Za-z0-9_-]{10,}\.",
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    )
)
# Deux instances pointant sur le même fichier ne doivent pas écrire le même
# temporaire concurrentiellement.
_FILE_LOCKS: dict[str, Lock] = {}
_LOCKS_GUARD = Lock()


def _file_lock(path: Path) -> Lock:
    with _LOCKS_GUARD:
        return _FILE_LOCKS.setdefault(str(path.resolve()), Lock())


class MemoryStore:
    def __init__(self, path: str | Path | None = None) -> None:
        default = Path(os.getenv("APPDATA", str(Path.home()))) / "Jarvis" / "memory.json"
        self.path = Path(path or os.getenv("JARVIS_MEMORY_FILE", str(default)))
        self._lock = Lock()
        self._data: dict[str, Any] = {"preferences": {}, "facts": []}
        self._load()

    def _load(self) -> None:
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return
        if isinstance(loaded, dict):
            preferences = loaded.get("preferences")
            facts = loaded.get("facts")
            self._data = {
                "preferences": preferences if isinstance(preferences, dict) else {},
                "facts": [fact for fact in facts if isinstance(fact, str)][-MAX_FACTS:]
                if isinstance(facts, list)
                else [],
            }

    def _save(self, data: dict[str, Any] | None = None) -> None:
        payload = json.dumps(self._data if data is None else data, ensure_ascii=False, indent=2)
        with _file_lock(self.path):
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_name(f".{self.path.name}.{uuid4().hex}.tmp")
            try:
                temporary.write_text(payload, encoding="utf-8")
                temporary.replace(self.path)
            finally:
                if temporary.exists():
                    temporary.unlink()

    @staticmethod
    def _is_secret(value: str) -> bool:
        text = str(value)
        lowered = text.casefold()
        if any(re.search(rf"\b{hint}\b", lowered) for hint in _SECRET_HINTS):
            return True
        return any(pattern.search(text) for pattern in _SECRET_PATTERNS)

    def _commit(self, change: Callable[[dict[str, Any]], bool]) -> bool:
        """Applique `change` sur une copie, puis persiste avant de publier."""
        with self._lock:
            candidate = deepcopy(self._data)
            if not change(candidate):
                return False
            try:
                self._save(candidate)
            except OSError:
                return False
            self._data = candidate
            return True

    def set_preference(self, key: str, value: str) -> bool:
        if self._is_secret(key) or self._is_secret(value):
            return False

        def change(data: dict[str, Any]) -> bool:
            data.setdefault("preferences", {})[str(key)] = str(value)
            return True

        return self._commit(change)

    def get_preference(self, key: str, default: str | None = None) -> str | None:
        with self._lock:
            return self._data.get("preferences", {}).get(key, default)

    def remember(self, fact: str) -> bool:
        value = str(fact).strip()
        if not value or self._is_secret(value):
            return False

        def change(data: dict[str, Any]) -> bool:
            facts: list[str] = data.setdefault("facts", [])
            if value in facts:
                return False
            data["facts"] = (facts + [value])[-MAX_FACTS:]
            return True

        return self._commit(change)

    def forget(self, fact: str) -> bool:
        value = str(fact).strip()

        def change(data: dict[str, Any]) -> bool:
            facts: list[str] = data.get("facts", [])
            if value not in facts:
                return False
            data["facts"] = [item for item in facts if item != value]
            return True

        return self._commit(change)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return json.loads(json.dumps(self._data, ensure_ascii=False))
