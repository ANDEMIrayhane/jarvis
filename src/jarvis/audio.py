from __future__ import annotations

from pathlib import Path
import tempfile

from .voice import WhisperTranscriber


class Microphone:
    def __init__(self, seconds: int = 5, sample_rate: int = 16000) -> None:
        self.seconds=seconds; self.sample_rate=sample_rate; self.transcriber=WhisperTranscriber()

    def listen(self) -> dict[str, object] | str:
        try:
            import sounddevice as sd
            import soundfile as sf
        except ImportError:
            return {
                "ok": False,
                "code": "module_missing",
                "module": "audio",
                "message": "Module audio absent. Ouvre le gestionnaire des modules pour l’installer.",
                "action": "open_module_manager",
            }
        recording=sd.rec(int(self.seconds*self.sample_rate),samplerate=self.sample_rate,channels=1,dtype="float32")
        sd.wait()
        with tempfile.TemporaryDirectory(prefix="jarvis-mic-") as folder:
            path=Path(folder)/"input.wav"; sf.write(path,recording,self.sample_rate)
            return self.transcriber.transcribe(path)
