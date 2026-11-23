from __future__ import annotations

import json
import os
from pathlib import Path
from threading import Lock
from typing import Any


class MemoryStore:
    def __init__(self, path: str | None = None) -> None:
        default = Path(os.getenv("APPDATA", Path.home())) / "Jarvis" / "memory.json"
        self.path = Path(path or os.getenv("JARVIS_MEMORY_FILE", default))
        self._lock = Lock()
        self._data: dict[str, Any] = {"preferences": {}, "facts": []}
        self._load()

    def _load(self) -> None:
        try:
            self._data = json.loads(self.path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            self._data = {"preferences": {}, "facts": []}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.path)

    def set_preference(self, key: str, value: str) -> None:
        with self._lock:
            self._data.setdefault("preferences", {})[key] = value
            self._save()

    def get_preference(self, key: str, default: str | None = None) -> str | None:
        with self._lock:
            return self._data.get("preferences", {}).get(key, default)

    def remember(self, fact: str) -> None:
        fact = fact.strip()
        if not fact:
            return
        with self._lock:
            facts = self._data.setdefault("facts", [])
            if fact not in facts:
                facts.append(fact)
                self._data["facts"] = facts[-100:]
                self._save()

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return json.loads(json.dumps(self._data, ensure_ascii=False))
