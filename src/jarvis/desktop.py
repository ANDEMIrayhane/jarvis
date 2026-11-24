"""Fenêtre native pywebview et cycle de vie de l'application."""

from __future__ import annotations

from pathlib import Path

from .bridge import DesktopApi


def main() -> None:
    web_dir = Path(__file__).with_name("web")
    if not (web_dir / "index.html").exists():
        raise SystemExit("Interface absente : lance `cd ui && npm ci && npm run build`.")

    try:
        import webview
    except ImportError as exc:
        raise SystemExit("Installe l'interface desktop : pip install -e '.[desktop]'") from exc

    api = DesktopApi()
    window = webview.create_window(
        "JARVIS // Assistant local",
        str(web_dir / "index.html"),
        js_api=api,
        width=1360,
        height=860,
        min_size=(960, 640),
        background_color="#080A0F",
        confirm_close=True,
    )

    def cleanup() -> None:
        api.vision.stop()
        api.barge_in.stop()
        api.hotkey.stop()
        api.assistant.speaker.stop()

    try:
        window.events.closed += cleanup
    except Exception:
        pass
    webview.start(debug=False)


if __name__ == "__main__":
    main()
