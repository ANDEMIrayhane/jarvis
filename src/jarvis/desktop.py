from __future__ import annotations

import json
from pathlib import Path

from .assistant import JarvisAssistant


class DesktopApi:
    def __init__(self) -> None:
        self.assistant = JarvisAssistant()

    def send_message(self, text: str) -> str:
        reply = self.assistant.handle(text)
        return json.dumps({"text": reply.text, "level": reply.level, "pending_action": reply.pending_action}, ensure_ascii=False)

    def get_status(self) -> str:
        return json.dumps({"name": "JARVIS", "mode": "local", "voice": "faster-whisper prêt à être activé"}, ensure_ascii=False)


def main() -> None:
    web_dir = Path(__file__).with_name("web")
    try:
        import webview
    except ImportError as exc:
        raise SystemExit("Installe l’interface desktop : pip install -e '.[desktop]'") from exc
    webview.create_window("JARVIS // Umbra Console", str(web_dir / "index.html"), js_api=DesktopApi(), width=1280, height=820, min_size=(960, 640), background_color="#09070b")
    webview.start(debug=False)


if __name__ == "__main__":
    main()
