from __future__ import annotations

from pathlib import Path
import os
import shutil


class InstalledApps:
    def list(self) -> list[dict[str, str]]:
        paths=[]
        if os.name == "nt":
            paths.extend([Path(os.getenv("APPDATA", ""))/"Microsoft/Windows/Start Menu/Programs", Path(os.getenv("PROGRAMDATA", ""))/"Microsoft/Windows/Start Menu/Programs"])
        result=[]
        for root in paths:
            if not root.exists(): continue
            for item in root.rglob("*.lnk"):
                result.append({"name":item.stem,"path":str(item)})
        for command in ("python", "ollama", "git", "code"):
            found=shutil.which(command)
            if found: result.append({"name":command,"path":found})
        unique={item["name"].casefold():item for item in result}
        return sorted(unique.values(), key=lambda x:x["name"].casefold())
