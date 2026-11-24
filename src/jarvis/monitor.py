"""Télémétrie locale. Aucune machine distante n'est interrogée."""

from __future__ import annotations

import os
import platform
import time
from typing import Any


class SystemMonitor:
    @staticmethod
    def _disk_path() -> str:
        return os.getenv("SystemDrive", "C:\\") if os.name == "nt" else "/"

    def snapshot(self) -> dict[str, Any]:
        base: dict[str, Any] = {"platform": platform.platform(), "available": False}
        try:
            import psutil
        except ImportError:
            base["message"] = "Installe l'extra monitor : pip install -e '.[monitor]'"
            return base
        try:
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage(self._disk_path())
            network = psutil.net_io_counters()
            base.update(
                {
                    "available": True,
                    "cpu_percent": round(psutil.cpu_percent(interval=0.05), 1),
                    "memory_percent": round(memory.percent, 1),
                    "disk_percent": round(disk.percent, 1),
                    "network_sent": network.bytes_sent if network else 0,
                    "network_recv": network.bytes_recv if network else 0,
                    "boot": time.strftime(
                        "%Y-%m-%d %H:%M:%S", time.localtime(psutil.boot_time())
                    ),
                }
            )
        except Exception:
            base["message"] = "Mesures système indisponibles."
        return base

    def connections(self) -> list[dict[str, str]]:
        try:
            import psutil
        except ImportError:
            return []
        try:
            return [
                {
                    "status": str(connection.status),
                    "local": str(connection.laddr),
                    "remote": str(connection.raddr) if connection.raddr else "",
                }
                for connection in psutil.net_connections(kind="inet")[:100]
            ]
        except Exception:
            return []
