"""OCR local opt-in. L'écran n'est capturé qu'après action explicite."""

from __future__ import annotations

from dataclasses import dataclass
from threading import Event, Lock, Thread
import time
from typing import Any

from .events import EventBus

MAX_BUFFER = 5000


@dataclass(frozen=True)
class VisionState:
    enabled: bool = False
    text: str = ""
    error: str | None = None
    updated_at: float | None = None


class ScreenVision:
    def __init__(self, interval: float = 2.0, bus: EventBus | None = None) -> None:
        self.interval = interval
        self.bus = bus
        self._stop = Event()
        self._lock = Lock()
        self._state = VisionState()
        self._thread: Thread | None = None

    def start(self) -> dict[str, Any]:
        if self._thread and self._thread.is_alive():
            return self.snapshot()
        self._stop.clear()
        self._set(VisionState(enabled=True, text=self.snapshot()["text"]))
        self._thread = Thread(target=self._loop, name="jarvis-ocr", daemon=True)
        self._thread.start()
        return self.snapshot()

    def stop(self) -> dict[str, Any]:
        self._stop.set()
        current = self.snapshot()
        self._set(VisionState(enabled=False, text=current["text"]))
        if self.bus:
            self.bus.emit("vision:state", enabled=False)
        return self.snapshot()

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "enabled": self._state.enabled,
                "text": self._state.text,
                "error": self._state.error,
                "updated_at": self._state.updated_at,
            }

    def _set(self, state: VisionState) -> None:
        with self._lock:
            self._state = state
        if self.bus:
            self.bus.emit(
                "vision:update",
                enabled=state.enabled,
                text=state.text,
                error=state.error,
            )

    def _loop(self) -> None:
        try:
            import mss
            import pytesseract
            from PIL import Image
        except ImportError:
            self._set(
                VisionState(
                    False,
                    "",
                    "Installe l'extra vision : pip install -e '.[vision]'",
                    time.time(),
                )
            )
            return
        try:
            with mss.mss() as screen:
                monitor = screen.monitors[1] if len(screen.monitors) > 1 else screen.monitors[0]
                while not self._stop.is_set():
                    shot = screen.grab(monitor)
                    image = Image.frombytes("RGB", shot.size, shot.rgb)
                    text = pytesseract.image_to_string(image, lang="fra+eng").strip()
                    self._set(VisionState(True, text[-MAX_BUFFER:], None, time.time()))
                    self._stop.wait(self.interval)
        except Exception as exc:
            self._set(VisionState(False, "", f"OCR indisponible : {type(exc).__name__}", time.time()))
