"""OCR local opt-in. L'écran n'est capturé qu'après action explicite."""

from __future__ import annotations

from dataclasses import dataclass
from threading import Event, RLock, Thread, current_thread
import time
from typing import Any, Callable

from .events import EventBus

MAX_BUFFER = 5000


@dataclass(frozen=True)
class VisionState:
    enabled: bool = False
    text: str = ""
    error: str | None = None
    updated_at: float | None = None


class ScreenVision:
    def __init__(
        self,
        interval: float = 2.0,
        bus: EventBus | None = None,
        capture: Callable[[], str] | None = None,
    ) -> None:
        self.interval = interval
        self.bus = bus
        self._capture = capture
        self._stop = Event()
        self._lock = RLock()
        self._state = VisionState()
        self._thread: Thread | None = None

    def _dependencies(self) -> str | None:
        """Vérifie les dépendances avant d'annoncer un état actif."""
        if self._capture is not None:
            return None
        try:
            import mss  # noqa: F401
            import pytesseract  # noqa: F401
            from PIL import Image  # noqa: F401
        except ImportError:
            return "Installe l'extra vision : pip install -e '.[vision]'"
        return None

    def _read_screen(self, dependencies: Any) -> str:
        if self._capture is not None:
            return str(self._capture())
        mss, pytesseract, Image = dependencies
        with mss.mss() as screen:
            monitor = screen.monitors[1] if len(screen.monitors) > 1 else screen.monitors[0]
            shot = screen.grab(monitor)
            image = Image.frombytes("RGB", shot.size, shot.rgb)
            return pytesseract.image_to_string(image, lang="fra+eng").strip()

    def start(self) -> dict[str, Any]:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return self.snapshot()
        error = self._dependencies()
        if error:
            self._set(VisionState(False, "", error, time.time()))
            return self.snapshot()
        with self._lock:
            if self._thread and self._thread.is_alive():
                return self.snapshot()
            stop = Event()
            self._stop = stop
            dependencies = None if self._capture else self._imports()
            thread = Thread(
                target=self._loop,
                args=(dependencies, stop),
                name="jarvis-ocr",
                daemon=True,
            )
            self._thread = thread
        # L'état `enabled` n'est posé qu'après une première lecture réussie,
        # dans _loop : un OCR indisponible n'est jamais annoncé actif.
        thread.start()
        return self.snapshot()

    @staticmethod
    def _imports() -> Any:
        import mss
        import pytesseract
        from PIL import Image

        return (mss, pytesseract, Image)

    def stop(self) -> dict[str, Any]:
        with self._lock:
            stop = self._stop
            thread = self._thread
            self._thread = None
        stop.set()
        if thread and thread.is_alive() and thread is not current_thread():
            thread.join(timeout=max(2.0, self.interval + 1.0))
        current = self.snapshot()
        # Écrit après le thread : aucun rapport d'activation ne peut survivre
        # à l'arrêt, même si la jointure a dû expirer.
        self._set(VisionState(False, current["text"], None, time.time()))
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

    def _loop(self, dependencies: Any, stop: Event) -> None:
        try:
            while not stop.is_set():
                text = self._read_screen(dependencies)
                if stop.is_set():
                    break
                self._set(VisionState(True, text[-MAX_BUFFER:], None, time.time()))
                stop.wait(self.interval)
        except Exception as exc:
            if not stop.is_set():
                self._set(VisionState(False, "", f"OCR indisponible : {type(exc).__name__}", time.time()))
