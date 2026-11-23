from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
from threading import Lock, Thread
from typing import Callable


class PiperSpeaker:
    def __init__(self, voice_model: str | None = None) -> None:
        self.voice_model=voice_model or os.getenv("JARVIS_PIPER_MODEL", ""); self.on_state: Callable[[str], None] | None=None; self._process: subprocess.Popen | None=None; self._lock=Lock()

    @property
    def available(self) -> bool: return bool(self.voice_model and Path(self.voice_model).exists())

    def speak(self, text: str) -> bool:
        if not self.available or not text.strip(): return False
        if self.on_state: self.on_state("speaking")
        try:
            with tempfile.TemporaryDirectory(prefix="jarvis-voice-") as tmp:
                wav=Path(tmp)/"reply.wav"
                process=subprocess.run(["piper","--model",self.voice_model,"--output_file",str(wav)],input=text,text=True,check=True,capture_output=True)
                if os.name == "nt":
                    import winsound
                    with self._lock: self._process=None
                    winsound.PlaySound(str(wav),winsound.SND_FILENAME)
                return process.returncode == 0
        except (OSError, subprocess.SubprocessError): return False
        finally:
            if self.on_state: self.on_state("idle")

    def speak_async(self, text: str) -> None:
        Thread(target=self.speak, args=(text,), daemon=True, name="jarvis-speech").start()

    def stop(self) -> None:
        with self._lock:
            if self._process and self._process.poll() is None: self._process.terminate()
        if os.name == "nt":
            try:
                import winsound
                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception: pass
        if self.on_state: self.on_state("idle")
