"""Mémoire locale JSON : préférences et faits validés par l'utilisateur.

Écriture atomique, verrou partagé, aucun secret n'est accepté ici.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from threading import Lock
from typing import Any

MAX_FACTS = 100
_SECRET_HINTS = ("api_key", "token", "password", "secret", "bearer")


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
                "facts": [fact for fact in facts if isinstance(fact, str)] if isinstance(facts, list) else [],
            }

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.path)

    @staticmethod
    def _is_secret(value: str) -> bool:
        lowered = value.casefold()
        return any(hint in lowered for hint in _SECRET_HINTS)

    def set_preference(self, key: str, value: str) -> bool:
        if self._is_secret(key) or self._is_secret(value):
            return False
        with self._lock:
            self._data.setdefault("preferences", {})[key] = value
            self._save()
        return True

    def get_preference(self, key: str, default: str | None = None) -> str | None:
        with self._lock:
            return self._data.get("preferences", {}).get(key, default)

    def remember(self, fact: str) -> bool:
        fact = fact.strip()
        if not fact or self._is_secret(fact):
            return False
        with self._lock:
            facts: list[str] = self._data.setdefault("facts", [])
            if fact not in facts:
                facts.append(fact)
                self._data["facts"] = facts[-MAX_FACTS:]
                self._save()
        return True

    def forget(self, fact: str) -> bool:
        with self._lock:
            facts: list[str] = self._data.get("facts", [])
            if fact not in facts:
                return False
            self._data["facts"] = [item for item in facts if item != fact]
            self._save()
        return True

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return json.loads(json.dumps(self._data, ensure_ascii=False))
