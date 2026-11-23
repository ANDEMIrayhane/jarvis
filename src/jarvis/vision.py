from __future__ import annotations

from dataclasses import dataclass
from threading import Event, Lock, Thread
import time


@dataclass(frozen=True)
class VisionState:
    enabled: bool = False
    text: str = ""
    error: str | None = None
    updated_at: float | None = None


class ScreenVision:
    """OCR local opt-in. L’écran n’est capturé que lorsque l’utilisateur active Vision."""

    def __init__(self, interval: float = 2.0) -> None:
        self.interval=interval; self._stop=Event(); self._lock=Lock(); self._state=VisionState(); self._thread: Thread | None=None

    def start(self) -> dict[str, object]:
        if self._thread and self._thread.is_alive(): return self.snapshot()
        self._stop.clear(); self._set(VisionState(enabled=True))
        self._thread=Thread(target=self._loop, name="jarvis-ocr", daemon=True); self._thread.start(); return self.snapshot()

    def stop(self) -> dict[str, object]:
        self._stop.set(); self._set(VisionState(enabled=False, text=self.snapshot()["text"])); return self.snapshot()

    def snapshot(self) -> dict[str, object]:
        with self._lock: return {"enabled": self._state.enabled, "text": self._state.text, "error": self._state.error, "updated_at": self._state.updated_at}

    def _set(self, state: VisionState) -> None:
        with self._lock: self._state=state

    def _loop(self) -> None:
        try:
            import mss, pytesseract
            from PIL import Image
        except ImportError:
            self._set(VisionState(False, "", "Installe l’extra vision : pip install -e '.[vision]'", time.time())); return
        try:
            with mss.mss() as screen:
                while not self._stop.is_set():
                    shot=screen.grab(screen.monitors[1] if len(screen.monitors)>1 else screen.monitors[0])
                    image=Image.frombytes("RGB", shot.size, shot.rgb)
                    text=pytesseract.image_to_string(image, lang="fra+eng").strip()
                    self._set(VisionState(True, text[-5000:], None, time.time())); self._stop.wait(self.interval)
        except Exception as exc:
            self._set(VisionState(False, "", str(exc), time.time()))
