"""Outils locaux à contrat explicite : notes, tâches, rappels, agenda, recherche.

Aucun outil n'exécute de commande shell. Les fichiers restent dans le dossier
de données de l'utilisateur. Chaque écriture renvoie un jeton d'annulation
qui permet de revenir en arrière sans supprimer le reste du fichier.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import uuid
from threading import Lock
from typing import Any

from .audit import default_data_dir

MAX_ITEMS = 200
MAX_SEARCH_FILES = 5000


class LocalTools:
    def __init__(self, data_dir: str | Path | None = None) -> None:
        self.dir = Path(data_dir) if data_dir else Path(os.getenv("JARVIS_DATA_DIR", str(default_data_dir())))
        self._lock = Lock()

    @property
    def notes_path(self) -> Path:
        return self.dir / "notes.md"

    @property
    def tasks_path(self) -> Path:
        return self.dir / "tasks.json"

    @property
    def reminders_path(self) -> Path:
        return self.dir / "reminders.json"

    @property
    def calendar_path(self) -> Path:
        return self.dir / "agenda.json"

    def _read_json(self, path: Path, fallback: Any) -> Any:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return fallback
        return value if isinstance(value, type(fallback)) else fallback

    def _write_json(self, path: Path, value: Any) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(path)

    @staticmethod
    def _now() -> str:
        return datetime.now().astimezone().isoformat(timespec="seconds")

    def note(self, text: str) -> dict[str, Any]:
        value = str(text).strip()
        if not value:
            return {"ok": False, "code": "empty_note", "message": "La note est vide."}
        with self._lock:
            self.dir.mkdir(parents=True, exist_ok=True)
            offset = self.notes_path.stat().st_size if self.notes_path.exists() else 0
            line = f"- {self._now()} — {value[:2000]}\n".encode("utf-8")
            with self.notes_path.open("ab") as stream:
                stream.write(line)
        # Le jeton porte la taille et l'empreinte de cette écriture : rejouer
        # une annulation après une note postérieure ne peut plus tronquer
        # cette dernière.
        digest = hashlib.sha256(line).hexdigest()[:16]
        return {
            "ok": True,
            "message": "Note enregistrée dans votre dossier local.",
            "undo": f"note:{offset}:{len(line)}:{digest}",
        }

    def task_add(self, text: str) -> dict[str, Any]:
        value = str(text).strip()
        if not value:
            return {"ok": False, "code": "empty_task", "message": "La tâche est vide."}
        with self._lock:
            tasks = self._read_json(self.tasks_path, [])
            task = {"id": uuid.uuid4().hex[:8], "text": value[:500], "done": False, "created": self._now()}
            tasks = (tasks + [task])[-MAX_ITEMS:]
            self._write_json(self.tasks_path, tasks)
        return {
            "ok": True,
            "message": f"Tâche ajoutée (référence {task['id']}).",
            "id": task["id"],
            "undo": f"task:{task['id']}",
        }

    def task_done(self, reference: str) -> dict[str, Any]:
        with self._lock:
            tasks = self._read_json(self.tasks_path, [])
            for task in tasks:
                if task.get("id") == reference or str(task.get("text", "")).casefold() == reference.strip().casefold():
                    was_done = bool(task.get("done"))
                    task["done"] = True
                    self._write_json(self.tasks_path, tasks)
                    return {
                        "ok": True,
                        "message": "Tâche marquée comme terminée." if not was_done else "Tâche déjà terminée.",
                        "undo": f"task_done:{task['id']}" if not was_done else "",
                    }
        return {"ok": False, "code": "task_not_found", "message": "Tâche introuvable."}

    def task_list(self) -> dict[str, Any]:
        tasks = self._read_json(self.tasks_path, [])
        return {"ok": True, "tasks": tasks}

    def reminder(self, text: str, due: str) -> dict[str, Any]:
        value = str(text).strip()
        if not value:
            return {"ok": False, "code": "empty_reminder", "message": "Le rappel est vide."}
        try:
            moment = datetime.fromisoformat(str(due))
        except (TypeError, ValueError):
            return {"ok": False, "code": "invalid_date", "message": "Date de rappel invalide."}
        with self._lock:
            reminders = self._read_json(self.reminders_path, [])
            item = {
                "id": uuid.uuid4().hex[:8],
                "text": value[:500],
                "due": (moment if moment.tzinfo else moment.astimezone()).isoformat(timespec="seconds"),
                "created": self._now(),
            }
            reminders = (reminders + [item])[-MAX_ITEMS:]
            self._write_json(self.reminders_path, reminders)
        return {
            "ok": True,
            "message": f"Rappel enregistré pour {item['due']}.",
            "id": item["id"],
            "undo": f"reminder:{item['id']}",
        }

    def calendar(self, title: str, start: str, minutes: int = 30) -> dict[str, Any]:
        value = str(title).strip()
        try:
            moment = datetime.fromisoformat(str(start))
            duration = max(5, min(int(minutes), 480))
        except (TypeError, ValueError):
            return {"ok": False, "code": "invalid_event", "message": "Événement invalide (date ou durée)."}
        if not value:
            return {"ok": False, "code": "empty_event", "message": "Le titre de l'événement est vide."}
        with self._lock:
            events = self._read_json(self.calendar_path, [])
            item = {
                "uid": uuid.uuid4().hex[:12],
                "title": value[:300],
                "start": (moment if moment.tzinfo else moment.astimezone()).isoformat(timespec="seconds"),
                "minutes": duration,
            }
            events = (events + [item])[-MAX_ITEMS:]
            self._write_json(self.calendar_path, events)
        return {
            "ok": True,
            "message": "Événement ajouté à votre agenda local.",
            "id": item["uid"],
            "undo": f"calendar:{item['uid']}",
        }

    def export_calendar(self) -> dict[str, Any]:
        events = self._read_json(self.calendar_path, [])
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Jarvis//Local//FR"]
        for item in events:
            try:
                start = datetime.fromisoformat(item["start"]).astimezone()
                end = start + timedelta(minutes=int(item.get("minutes", 30)))
            except (KeyError, TypeError, ValueError):
                continue
            title = str(item.get("title", "")).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", " ")
            lines.extend(
                [
                    "BEGIN:VEVENT",
                    f"UID:{item.get('uid', uuid.uuid4().hex[:12])}@jarvis-local",
                    f"DTSTAMP:{start.strftime('%Y%m%dT%H%M%SZ')}",
                    f"DTSTART:{start.strftime('%Y%m%dT%H%M%SZ')}",
                    f"DTEND:{end.strftime('%Y%m%dT%H%M%SZ')}",
                    f"SUMMARY:{title}",
                    "END:VEVENT",
                ]
            )
        lines.append("END:VCALENDAR")
        target = self.dir / "agenda.ics"
        with self._lock:
            self.dir.mkdir(parents=True, exist_ok=True)
            target.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
        return {"ok": True, "path": str(target), "message": f"Agenda exporté : {len(events)} événement(s).", "events": len(events)}

    def search(self, folder: str, query: str, limit: int = 20) -> dict[str, Any]:
        value = str(query).strip().casefold()
        if len(value) < 2:
            return {"ok": False, "code": "short_query", "message": "Saisis au moins 2 caractères pour chercher."}
        root = Path(str(folder).strip()).expanduser()
        try:
            root = root.resolve(strict=True)
        except (OSError, RuntimeError):
            return {"ok": False, "code": "folder_not_found", "message": "Dossier introuvable."}
        if not root.is_dir():
            return {"ok": False, "code": "not_a_folder", "message": "Le chemin indiqué n'est pas un dossier."}
        matches: list[dict[str, str]] = []
        visited = 0
        for directory, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = [name for name in dirs if not name.startswith(".")][:200]
            for name in sorted(files)[:200]:
                if visited >= MAX_SEARCH_FILES or len(matches) >= limit:
                    break
                visited += 1
                path = Path(directory) / name
                try:
                    if path.is_symlink() or not path.is_file() or path.stat().st_size > 1_000_000:
                        continue
                    filename_match = value in name.casefold()
                    snippet = ""
                    if not filename_match:
                        content = path.read_text(encoding="utf-8", errors="ignore")
                        position = content.casefold().find(value)
                        if position < 0:
                            continue
                        snippet = " ".join(content[max(0, position - 60) : position + 120].split())
                    relative = path.relative_to(root).as_posix()
                    matches.append({"path": relative, "line": snippet[:180]})
                except (OSError, ValueError):
                    continue
        return {"ok": True, "folder": str(root), "matches": matches}

    def undo(self, token: str) -> dict[str, Any]:
        kind, _, reference = str(token).partition(":")
        with self._lock:
            if kind == "note":
                parts = reference.split(":")
                if len(parts) != 3:
                    # Les anciens jetons `note:<offset>` ne prouvent plus rien :
                    # les refuser vaut mieux que tronquer une écriture future.
                    return {"ok": False, "code": "invalid_undo", "message": "Annulation impossible."}
                try:
                    offset, length, digest = int(parts[0]), int(parts[1]), parts[2]
                except ValueError:
                    return {"ok": False, "code": "invalid_undo", "message": "Annulation impossible."}
                if not self.notes_path.exists():
                    return {"ok": False, "code": "nothing_to_undo", "message": "Rien à annuler."}
                size = self.notes_path.stat().st_size
                if offset < 0 or length <= 0 or offset + length != size:
                    return {
                        "ok": False,
                        "code": "undo_stale",
                        "message": "Le fichier a changé depuis cette note : annulation refusée.",
                    }
                with self.notes_path.open("rb") as stream:
                    stream.seek(offset)
                    written = stream.read(length)
                if hashlib.sha256(written).hexdigest()[:16] != digest:
                    return {
                        "ok": False,
                        "code": "undo_stale",
                        "message": "Le contenu visé a changé : annulation refusée.",
                    }
                with self.notes_path.open("r+b") as stream:
                    stream.truncate(offset)
                return {"ok": True, "message": "Note retirée, sans toucher aux suivantes."}
            for path, key in (
                (self.tasks_path, "id"),
                (self.reminders_path, "id"),
                (self.calendar_path, "uid"),
            ):
                items = self._read_json(path, [])
                changed = False
                remaining = []
                for item in items:
                    if kind == "task_done" and str(item.get("id")) == reference:
                        item["done"] = False
                        changed = True
                        remaining.append(item)
                        continue
                    if str(item.get(key)) == reference:
                        changed = True
                        continue
                    remaining.append(item)
                if changed:
                    self._write_json(path, remaining)
                    return {"ok": True, "message": "Dernière étape annulée."}
        return {"ok": False, "code": "nothing_to_undo", "message": "Aucune étape réversible à annuler."}

    def snapshot(self) -> dict[str, Any]:
        tasks = self._read_json(self.tasks_path, [])
        reminders = self._read_json(self.reminders_path, [])
        events = self._read_json(self.calendar_path, [])
        notes_count = 0
        try:
            notes_count = len(self.notes_path.read_text(encoding="utf-8").splitlines())
        except (FileNotFoundError, OSError, UnicodeDecodeError):
            pass
        return {
            "ok": True,
            "data_dir": str(self.dir),
            "notes": notes_count,
            "tasks": tasks,
            "reminders": reminders,
            "events": events,
            "calendar_exported": (self.dir / "agenda.ics").exists(),
        }
