from __future__ import annotations

from pathlib import Path
import tempfile

from .voice import WhisperTranscriber


class Microphone:
    def __init__(self, seconds: int = 5, sample_rate: int = 16000) -> None:
        self.seconds=seconds; self.sample_rate=sample_rate; self.transcriber=WhisperTranscriber()

    def listen(self) -> str:
        try:
            import sounddevice as sd
            import soundfile as sf
        except ImportError as exc:
            raise RuntimeError("Installe l’extra audio : pip install -e '.[audio]'") from exc
        recording=sd.rec(int(self.seconds*self.sample_rate),samplerate=self.sample_rate,channels=1,dtype="float32")
        sd.wait()
        with tempfile.TemporaryDirectory(prefix="jarvis-mic-") as folder:
            path=Path(folder)/"input.wav"; sf.write(path,recording,self.sample_rate)
            return self.transcriber.transcribe(path)
