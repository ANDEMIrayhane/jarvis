from __future__ import annotations

import sys
from types import ModuleType

from jarvis.events import EventBus
from jarvis.speech import PiperSpeaker
from jarvis.voice import sentence_chunks


def test_sentence_chunks_are_short_and_ordered():
    assert sentence_chunks("Bonjour. Comment vas-tu ? Très bien!") == [
        "Bonjour.",
        "Comment vas-tu ?",
        "Très bien!",
    ]


def test_speaker_without_model_is_unavailable():
    speaker = PiperSpeaker(voice_model=None)
    assert speaker.available is False
    assert speaker.speak("bonjour") is False


def test_stop_interrupts_playback(settings, monkeypatch):
    fake_sd = ModuleType("sounddevice")
    fake_sd.stopped = 0
    fake_sd.played = []

    def stop():
        fake_sd.stopped += 1

    def play(data, samplerate):
        fake_sd.played.append((list(data), samplerate))

    fake_sd.stop = stop
    fake_sd.play = play
    monkeypatch.setitem(sys.modules, "sounddevice", fake_sd)

    fake_sf = ModuleType("soundfile")
    fake_sf.read = lambda path, dtype: ([0.0] * 22050, 22050)
    monkeypatch.setitem(sys.modules, "soundfile", fake_sf)

    class FakeSynthesizer:
        available = True

        def synthesize_wav(self, text, destination):
            return True, 22050

    bus = EventBus()
    speaker = PiperSpeaker(voice_model="/tmp/fake.onnx", bus=bus, synthesizer=FakeSynthesizer())
    speaker.speak("Bonjour. Au revoir.")
    assert speaker.available is True
    assert len(fake_sd.played) == 2
    assert fake_sd.stopped >= 2
    assert any(event.get("value") == "speak" for event in bus.peek())
    assert any(event.get("value") == "idle" for event in bus.peek())

    speaker.stop()
    assert speaker._stop.is_set() is True


def test_speaker_emits_real_speech_levels(monkeypatch):
    """Le globe doit pouvoir piloter sa forme d'onde avec le signal Piper réel."""
    fake_sd = ModuleType("sounddevice")
    fake_sd.play = lambda data, samplerate: None
    fake_sd.stop = lambda: None
    monkeypatch.setitem(sys.modules, "sounddevice", fake_sd)

    fake_sf = ModuleType("soundfile")
    fake_sf.read = lambda path, dtype: ([0.5] * 4410, 22050)
    monkeypatch.setitem(sys.modules, "soundfile", fake_sf)

    class FakeSynthesizer:
        available = True

        def synthesize_wav(self, text, destination):
            return True, 22050

    bus = EventBus()
    speaker = PiperSpeaker(voice_model="/tmp/fake.onnx", bus=bus, synthesizer=FakeSynthesizer())
    assert speaker.speak("Bonjour.") is True
    levels = [event["level"] for event in bus.peek() if event["kind"] == "speech:level"]
    assert levels
    assert max(levels) >= 0.4
