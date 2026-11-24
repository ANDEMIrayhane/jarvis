"""Capture microphone et transcription locale, avec erreurs structurées."""

from __future__ import annotations

from pathlib import Path
import tempfile

from .events import EventBus
from .voice import WhisperTranscriber


class Microphone:
    def __init__(
        self,
        seconds: int = 5,
        sample_rate: int = 16_000,
        transcriber: WhisperTranscriber | None = None,
        bus: EventBus | None = None,
    ) -> None:
        self.seconds = seconds
        self.sample_rate = sample_rate
        self.transcriber = transcriber or WhisperTranscriber()
        self.bus = bus

    @staticmethod
    def _missing() -> dict[str, object]:
        return {
            "ok": False,
            "code": "module_missing",
            "module": "audio",
            "message": "Module audio absent. Ouvre le gestionnaire des modules pour l'installer.",
            "action": "open_module_manager",
        }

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
            recording = sd.rec(
                int(self.seconds * self.sample_rate),
                samplerate=self.sample_rate,
                channels=1,
                dtype="float32",
            )
            sd.wait()
            with tempfile.TemporaryDirectory(prefix="jarvis-mic-") as folder:
                path = Path(folder) / "input.wav"
                sf.write(path, recording, self.sample_rate)
                text = self.transcriber.transcribe(path)
            result: dict[str, object] | str = {"ok": True, "text": text} if text else {
                "ok": True, "text": "", "message": "Aucune parole détectée."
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
