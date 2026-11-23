from __future__ import annotations

import json
from pathlib import Path

from .assistant import JarvisAssistant
from .audio import Microphone
from .monitor import SystemMonitor
from .vision import ScreenVision


class DesktopApi:
    def __init__(self) -> None:
        self.assistant=JarvisAssistant(); self.monitor=SystemMonitor(); self.vision=ScreenVision(); self.microphone=Microphone()

    def send_message(self, text: str) -> str:
        reply=self.assistant.handle(text)
        self.assistant.speaker.speak(reply.text)
        return json.dumps({"text":reply.text,"level":reply.level,"pending_action":reply.pending_action,"metrics":self.assistant.metrics.snapshot()},ensure_ascii=False)

    def listen(self) -> str:
        return json.dumps({"text":self.microphone.listen()},ensure_ascii=False)

    def get_dashboard(self) -> str:
        return json.dumps({"system":self.monitor.snapshot(),"metrics":self.assistant.metrics.snapshot(),"vision":self.vision.snapshot(),"speech_available":self.assistant.speaker.available},ensure_ascii=False)

    def get_actions(self) -> str:
        return json.dumps(self.assistant.actions.CATALOG,ensure_ascii=False)

    def start_vision(self) -> str: return json.dumps(self.vision.start(),ensure_ascii=False)
    def stop_vision(self) -> str: return json.dumps(self.vision.stop(),ensure_ascii=False)


def main() -> None:
    web_dir=Path(__file__).with_name("web")
    try: import webview
    except ImportError as exc: raise SystemExit("Installe l’interface desktop : pip install -e '.[desktop]'") from exc
    webview.create_window("JARVIS // Umbra Console",str(web_dir/"index.html"),js_api=DesktopApi(),width=1280,height=820,min_size=(960,640),background_color="#09070b")
    webview.start(debug=False)


if __name__ == "__main__": main()
