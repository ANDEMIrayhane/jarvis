from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
from typing import Callable


class PiperSpeaker:
    """Adaptateur Piper local. La voix est configurable ; aucune voix genrée n’est imposée par Jarvis."""

    def __init__(self, voice_model: str | None = None) -> None:
        self.voice_model = voice_model or os.getenv("JARVIS_PIPER_MODEL", "")
        self.on_state: Callable[[str], None] | None = None

    @property
    def available(self) -> bool:
        return bool(self.voice_model and Path(self.voice_model).exists())

    def speak(self, text: str) -> bool:
        if not self.available or not text.strip():
            return False
        if self.on_state: self.on_state("speaking")
        try:
            with tempfile.TemporaryDirectory(prefix="jarvis-voice-") as tmp:
                wav = Path(tmp) / "reply.wav"
                subprocess.run(["piper", "--model", self.voice_model, "--output_file", str(wav)], input=text, text=True, check=True, capture_output=True)
                if os.name == "nt":
                    import winsound
                    winsound.PlaySound(str(wav), winsound.SND_FILENAME)
                return True
        finally:
            if self.on_state: self.on_state("idle")
