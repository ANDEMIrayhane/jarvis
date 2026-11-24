from __future__ import annotations

import json
from pathlib import Path

from .apps import InstalledApps
from .assistant import JarvisAssistant
from .audio import Microphone
from .monitor import SystemMonitor
from .module_manager import ModuleManager
from .vision import ScreenVision


class DesktopApi:
    def __init__(self) -> None:
        self.assistant=JarvisAssistant(); self.monitor=SystemMonitor(); self.vision=ScreenVision(); self.microphone=Microphone(); self.apps=InstalledApps(); self.modules=ModuleManager()

    def send_message(self, text: str) -> str:
        reply=self.assistant.handle(text)
        self.assistant.speaker.speak_async(reply.text)
        return json.dumps({"text":reply.text,"level":reply.level,"pending_action":reply.pending_action,"kind":reply.kind,"metrics":self.assistant.metrics.snapshot()},ensure_ascii=False)

    def stop_speaking(self) -> str:
        self.assistant.speaker.stop(); return json.dumps({"ok":True})

    def listen(self) -> str:
        result=self.microphone.listen()
        if isinstance(result, dict): return json.dumps(result,ensure_ascii=False)
        return json.dumps({"ok":True,"text":result},ensure_ascii=False)

    def get_dashboard(self) -> str:
        return json.dumps({"system":self.monitor.snapshot(),"metrics":self.assistant.metrics.snapshot(),"vision":self.vision.snapshot(),"speech_available":self.assistant.speaker.available,"provider":self.assistant.providers.status(),"memory":self.assistant.memory.snapshot()},ensure_ascii=False)

    def get_actions(self) -> str: return json.dumps(self.assistant.actions.CATALOG,ensure_ascii=False)
    def get_installed_apps(self) -> str: return json.dumps(self.apps.list(),ensure_ascii=False)
    def save_api_key(self, provider: str, api_key: str) -> str: return json.dumps({"saved":self.assistant.providers.save_key(provider,api_key)})
    def configure_provider(self, provider: str, model: str, online: bool) -> str:
        self.assistant.providers.configure(provider,model,online); return json.dumps(self.assistant.providers.status(),ensure_ascii=False)
    def start_vision(self) -> str: return json.dumps(self.vision.start(),ensure_ascii=False)
    def stop_vision(self) -> str: return json.dumps(self.vision.stop(),ensure_ascii=False)
    def get_modules(self) -> str: return json.dumps(self.modules.list_profiles(),ensure_ascii=False)
    def verify_module(self, profile: str) -> str: return json.dumps(self.modules.verify(profile),ensure_ascii=False)
    def install_module(self, profile: str, confirmed: bool = False) -> str: return json.dumps(self.modules.install(profile, confirmed),ensure_ascii=False)


def main() -> None:
    web_dir=Path(__file__).with_name("web")
    try: import webview
    except ImportError as exc: raise SystemExit("Installe l’interface desktop : pip install -e '.[desktop]'") from exc
    webview.create_window("JARVIS // Umbra Console",str(web_dir/"index.html"),js_api=DesktopApi(),width=1280,height=820,min_size=(960,640),background_color="#09070b",confirm_close=True)
    webview.start(debug=False)


if __name__ == "__main__": main()
