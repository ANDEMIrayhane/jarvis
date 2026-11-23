from __future__ import annotations

from pathlib import Path


class WhisperTranscriber:
    """Chargement différé de faster-whisper pour ne pas ralentir l’ouverture de l’interface."""

    def __init__(self, model_size: str = "small", device: str = "cpu", compute_type: str = "int8") -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self._model = None

    def _load(self):
        if self._model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise RuntimeError("Installe l’extra audio : pip install -e '.[audio]'") from exc
            self._model = WhisperModel(self.model_size, device=self.device, compute_type=self.compute_type)
        return self._model

    def transcribe(self, audio_path: str | Path, language: str = "fr") -> str:
        segments, _ = self._load().transcribe(str(audio_path), language=language, vad_filter=True)
        return " ".join(segment.text.strip() for segment in segments).strip()
