"""Synthèse vocale Piper et lecture interruptible.

Contrairement à l'ancienne version, le sous-processus n'est plus lancé en
`subprocess.run` bloquant : chaque phrase est synthétisée puis lue avec
sounddevice, et `stop()` interrompt réellement la lecture en cours.
"""

from __future__ import annotations

from pathlib import Path
from threading import Event, Thread
import tempfile
from time import monotonic
from typing import Any

from .audio import audio_level
from .events import EventBus
from .voice import PiperSynthesizer, sentence_chunks


class PiperSpeaker:
    def __init__(
        self,
        voice_model: str | Path | None = None,
        bus: EventBus | None = None,
        synthesizer: PiperSynthesizer | None = None,
    ) -> None:
        self.model_path = Path(voice_model) if voice_model else None
        self.bus = bus
        self.synthesizer = synthesizer or PiperSynthesizer(self.model_path)
        self._stop = Event()
        self._thread: Thread | None = None

    @property
    def available(self) -> bool:
        return self.synthesizer.available

    @property
    def is_speaking(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def set_voice(self, model_path: str | Path | None) -> bool:
        """Change la voix Piper sans redémarrer l'application."""
        self.stop()
        self.model_path = Path(model_path) if model_path else None
        self.synthesizer.model_path = self.model_path
        self.synthesizer._voice = None
        return self.available

    def _state(self, value: str) -> None:
        if self.bus:
            self.bus.emit("presence", value=value)

    def _play(self, data: Any, sample_rate: int) -> None:
        try:
            import sounddevice as sd
        except ImportError:
            return
        rate = sample_rate or 22_050
        size = len(data) if hasattr(data, "__len__") else 0
        duration = size / rate
        start = monotonic()
        deadline = start + duration
        block = max(1, int(0.05 * rate))
        sd.stop()
        sd.play(data, samplerate=rate)
        try:
            while not self._stop.is_set() and monotonic() < deadline:
                if self.bus:
                    # Niveau réel du signal en cours de lecture : l'interface
                    # pilote la forme d'onde du globe avec cette valeur.
                    offset = min(size, max(0, int((monotonic() - start) * rate)))
                    window = data[offset : offset + block]
                    self.bus.emit("speech:level", level=round(audio_level(window), 4))
                self._stop.wait(0.05)
        finally:
            sd.stop()

    def speak(self, text: str) -> bool:
        if not self.available or not text.strip():
            return False
        self._stop.clear()
        self._state("speak")
        success = False
        try:
            with tempfile.TemporaryDirectory(prefix="jarvis-voice-") as folder:
                for index, sentence in enumerate(sentence_chunks(text)):
                    if self._stop.is_set():
                        break
                    wav = Path(folder) / f"reply-{index}.wav"
                    ok, sample_rate = self.synthesizer.synthesize_wav(sentence, wav)
                    if not ok or self._stop.is_set():
                        continue
                    try:
                        import soundfile as sf

                        data, rate = sf.read(wav, dtype="float32")
                    except Exception:
                        continue
                    self._play(data, rate or sample_rate)
                    success = True
        except Exception:
            success = False
        finally:
            self._state("idle")
        return success

    def speak_async(self, text: str) -> None:
        self.stop()
        self._thread = Thread(target=self.speak, args=(text,), daemon=True, name="jarvis-speech")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        try:
            import sounddevice as sd

            sd.stop()
        except Exception:
            pass
        self._state("idle")
