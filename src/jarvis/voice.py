"""Moteurs vocaux locaux, chargés paresseusement.

- Transcription : faster-whisper (CTranslate2) avec filtre VAD Silero intégré.
- Synthèse : Piper (Open Home Foundation), modèle ONNX local.
Les deux moteurs restent hors du chemin de démarrage de l'interface.
"""

from __future__ import annotations

from pathlib import Path
import subprocess
from typing import Any


class WhisperTranscriber:
    def __init__(self, model_size: str = "small", device: str = "cpu", compute_type: str = "int8") -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self._model: Any | None = None

    def _load(self) -> Any:
        if self._model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise RuntimeError("Installe l'extra audio : pip install -e '.[audio]'") from exc
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
            )
        return self._model

    def transcribe(self, audio_path: str | Path, language: str = "fr") -> str:
        segments, _ = self._load().transcribe(
            str(audio_path),
            language=language,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        return " ".join(segment.text.strip() for segment in segments).strip()


class PiperSynthesizer:
    """Synthèse Piper locale, avec repli sur l'exécutable si l'API Python manque."""

    def __init__(self, model_path: str | Path | None) -> None:
        self.model_path = Path(model_path) if model_path else None
        self._voice: Any | None = None

    @property
    def available(self) -> bool:
        return bool(self.model_path and self.model_path.exists())

    def _python_voice(self) -> Any | None:
        if not self.available:
            return None
        if self._voice is None:
            try:
                from piper import PiperVoice

                self._voice = PiperVoice.load(str(self.model_path))
            except Exception:
                return None
        return self._voice

    def synthesize_wav(self, text: str, destination: str | Path) -> tuple[bool, int]:
        """Écrit un WAV et renvoie (succès, fréquence d'échantillonnage)."""
        if not self.available or not text.strip():
            return False, 0
        voice = self._python_voice()
        if voice is not None:
            try:
                with open(destination, "wb") as stream:
                    voice.synthesize_wav(text, stream)
                return True, int(getattr(voice.config, "sample_rate", 22050))
            except Exception:
                pass
        return self._synthesize_cli(text, destination)

    def _synthesize_cli(self, text: str, destination: str | Path) -> tuple[bool, int]:
        try:
            completed = subprocess.run(
                ["piper", "--model", str(self.model_path), "--output_file", str(destination)],
                input=text,
                text=True,
                capture_output=True,
                check=True,
                timeout=120,
            )
        except (OSError, subprocess.SubprocessError):
            return False, 0
        if completed.returncode != 0:
            return False, 0
        try:
            import wave

            with wave.open(str(destination), "rb") as audio:
                return True, audio.getframerate()
        except Exception:
            return True, 22050


def sentence_chunks(text: str) -> list[str]:
    """Découpe en phrases courtes pour rendre l'interruption réactive."""
    import re

    parts = re.split(r"(?<=[.!?…])\s+|\n+", text.strip())
    return [part.strip() for part in parts if part.strip()]
