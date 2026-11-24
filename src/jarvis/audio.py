"""Capture microphone, détection de fin de parole et barge-in local.

La capture s'arrête quand l'utilisateur se tait (VAD énergétique), avec un
plafond de durée. Le barge-in surveille le micro pendant la synthèse et
interrompt Piper dès que l'utilisateur reparle. Tout est mesuré sur l'audio
local ; aucun échantillon n'est envoyé.
"""

from __future__ import annotations

from math import sqrt
from pathlib import Path
import tempfile
from threading import Event, Thread
from time import monotonic
from typing import Any, Callable

from .events import EventBus
from .voice import WhisperTranscriber


def audio_level(block: Any) -> float:
    """RMS d'un bloc audio, sans dépendance à NumPy."""
    values = list(block)
    if not values:
        return 0.0
    return sqrt(sum(float(value) * float(value) for value in values) / len(values))


class VoiceGate:
    """Détecte la fin de parole avec silence prolongé et durée maximale."""

    def __init__(
        self,
        threshold: float = 0.012,
        hangover: float = 0.45,
        min_seconds: float = 0.25,
        max_seconds: float = 15.0,
        block_seconds: float = 0.05,
    ) -> None:
        self.threshold = threshold
        self.hangover = hangover
        self.min_seconds = min_seconds
        self.max_seconds = max_seconds
        self.block_seconds = block_seconds
        self.started: float | None = None
        self.last_voice = 0.0

    def feed(self, level: float, elapsed: float) -> bool:
        """Renvoie True quand l'enregistrement doit s'arrêter."""
        if level >= self.threshold:
            if self.started is None:
                self.started = elapsed
            self.last_voice = elapsed
        if (
            self.started is not None
            and elapsed - self.last_voice >= self.hangover
            and self.last_voice - self.started >= self.min_seconds
        ):
            return True
        return elapsed >= self.max_seconds


class BargeInDetector:
    """Détecte quelques blocs parlés consécutifs pour éviter les faux positives."""

    def __init__(self, threshold: float = 0.02, hits: int = 3) -> None:
        self.threshold = threshold
        self.hits = hits
        self._count = 0

    def feed(self, level: float) -> bool:
        self._count = self._count + 1 if level >= self.threshold else 0
        return self._count >= self.hits


class BargeInMonitor:
    def __init__(self, bus: EventBus | None = None, detector: BargeInDetector | None = None) -> None:
        self.bus = bus
        self.detector = detector or BargeInDetector()
        self._stop = Event()
        self._thread: Thread | None = None

    def _listen(self, alive: Callable[[], bool], on_speech: Callable[[], None], timeout: float) -> None:
        try:
            import sounddevice as sd
        except ImportError:
            return
        block = int(0.05 * 16_000)
        deadline = monotonic() + timeout
        try:
            with sd.InputStream(samplerate=16_000, channels=1, dtype="float32") as stream:
                while not self._stop.is_set() and alive() and monotonic() < deadline:
                    data, _ = stream.read(block)
                    if self.detector.feed(audio_level(data)):
                        if self.bus:
                            self.bus.emit("audio:barge_in", value=True)
                        on_speech()
                        break
        except Exception:
            return

    def watch(self, alive: Callable[[], bool], on_speech: Callable[[], None], timeout: float = 60) -> None:
        """Bloquant : surveille le micro tant que la parole est en cours."""
        self._stop.clear()
        self._listen(alive, on_speech, timeout)

    def watch_async(
        self, alive: Callable[[], bool], on_speech: Callable[[], None], timeout: float = 60
    ) -> None:
        self.stop()
        self._thread = Thread(
            target=self.watch, args=(alive, on_speech, timeout), daemon=True, name="jarvis-barge-in"
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()


class Microphone:
    def __init__(
        self,
        seconds: int = 5,
        sample_rate: int = 16_000,
        transcriber: WhisperTranscriber | None = None,
        bus: EventBus | None = None,
        vad: bool = True,
    ) -> None:
        self.seconds = seconds
        self.sample_rate = sample_rate
        self.transcriber = transcriber or WhisperTranscriber()
        self.bus = bus
        self.vad = vad

    @staticmethod
    def _missing() -> dict[str, object]:
        return {
            "ok": False,
            "code": "module_missing",
            "module": "audio",
            "message": "Module audio absent. Ouvre le gestionnaire des modules pour l'installer.",
            "action": "open_module_manager",
        }

    def _record_vad(self, sd: Any) -> Any:
        gate = VoiceGate(block_seconds=0.05, max_seconds=max(5.0, float(self.seconds) * 3))
        frames: list[Any] = []
        started = monotonic()
        with sd.InputStream(samplerate=self.sample_rate, channels=1, dtype="float32") as stream:
            while True:
                data, _ = stream.read(int(self.sample_rate * gate.block_seconds))
                frames.append(data)
                elapsed = monotonic() - started
                level = audio_level(data)
                if self.bus and len(frames) % 4 == 0:
                    self.bus.emit("audio:level", level=round(level, 4))
                if gate.feed(level, elapsed):
                    break
        return frames

    def listen(self) -> dict[str, object] | str:
        if self.bus:
            self.bus.emit("presence", value="listen")
        try:
            import sounddevice as sd
            import soundfile as sf
        except ImportError:
            if self.bus:
                self.bus.emit("presence", value="idle")
            return self._missing()

        try:
            with tempfile.TemporaryDirectory(prefix="jarvis-mic-") as folder:
                path = Path(folder) / "input.wav"
                if self.vad:
                    try:
                        frames = self._record_vad(sd)
                        from numpy import concatenate

                        sf.write(path, concatenate(frames), self.sample_rate)
                    except Exception:
                        recording = sd.rec(
                            int(self.seconds * self.sample_rate),
                            samplerate=self.sample_rate,
                            channels=1,
                            dtype="float32",
                        )
                        sd.wait()
                        sf.write(path, recording, self.sample_rate)
                else:
                    recording = sd.rec(
                        int(self.seconds * self.sample_rate),
                        samplerate=self.sample_rate,
                        channels=1,
                        dtype="float32",
                    )
                    sd.wait()
                    sf.write(path, recording, self.sample_rate)
                text = self.transcriber.transcribe(path)
            result: dict[str, object] | str = {"ok": True, "text": text} if text else {
                "ok": True,
                "text": "",
                "message": "Aucune parole détectée.",
            }
        except Exception as exc:  # jamais de traceback dans l'interface
            result = {
                "ok": False,
                "code": "audio_failed",
                "module": "audio",
                "message": f"Capture audio impossible : {type(exc).__name__}.",
                "action": "open_module_manager",
            }
        finally:
            if self.bus:
                self.bus.emit("presence", value="idle")
        return result
