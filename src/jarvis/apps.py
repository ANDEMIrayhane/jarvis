"""Inventaire local des applications. Ne lance jamais rien."""

from __future__ import annotations

import os
from pathlib import Path
import shutil


class InstalledApps:
    def list(self) -> list[dict[str, str]]:
        roots: list[Path] = []
        if os.name == "nt":
            roots = [
                Path(os.getenv("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
                Path(os.getenv("PROGRAMDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
            ]
        items: list[dict[str, str]] = []
        for root in roots:
            if not root.exists():
                continue
            try:
                for shortcut in root.rglob("*.lnk"):
                    items.append({"name": shortcut.stem, "path": str(shortcut)})
            except OSError:
                continue
        for command in ("python", "ollama", "git", "code"):
            found = shutil.which(command)
            if found:
                items.append({"name": command, "path": found})
        unique = {item["name"].casefold(): item for item in items}
        return sorted(unique.values(), key=lambda item: item["name"].casefold())
