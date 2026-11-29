"""Fenêtre native pywebview et cycle de vie de l'application."""

from __future__ import annotations

import ctypes
import logging
from logging.handlers import RotatingFileHandler
import platform
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .audit import default_data_dir, redact
from .bridge import DesktopApi, build_bridge
from .navigation import install_webview_guard

LOG = logging.getLogger("jarvis.desktop")
_STARTUP_HANDLER = "_jarvis_startup_handler"

# Réglages pywebview 5.x réellement existants. `ALLOWED_ORIGINS` n'existe pas
# dans cette version : l'isolation repose sur `js_api=None` + `Window.expose()`
# et sur le serveur HTTP loopback, pas sur une option inventée.
_SECURITY_SETTINGS: dict[str, object] = {
    "ALLOW_DOWNLOADS": False,
    "ALLOW_FILE_URLS": False,
    "OPEN_EXTERNAL_LINKS_IN_BROWSER": True,
    "OPEN_DEVTOOLS_IN_DEBUG": False,
}


class _RedactingFormatter(logging.Formatter):
    """Masque les secrets avant toute écriture dans un journal local."""

    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


def _log_path() -> Path:
    return default_data_dir() / "startup.log"


def _configure_logging() -> Path | None:
    """Installe un journal avant l'ouverture de la fenêtre.

    `DEMARRER.bat` lance `pythonw.exe` : sans ce journal, une erreur
    survenue avant `webview.create_window()` reste invisible.
    """
    root = logging.getLogger()
    if any(getattr(handler, _STARTUP_HANDLER, False) for handler in root.handlers):
        return _log_path()
    try:
        path = _log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        formatter = _RedactingFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        file_handler = RotatingFileHandler(
            path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        setattr(file_handler, _STARTUP_HANDLER, True)
        root.addHandler(file_handler)
        if sys.stderr is not None:
            console = logging.StreamHandler(sys.stderr)
            console.setFormatter(formatter)
            setattr(console, _STARTUP_HANDLER, True)
            root.addHandler(console)
        root.setLevel(logging.INFO)
        return path
    except OSError:
        return None


def _show_error(message: str) -> None:
    """Affiche un message natif sur Windows, sans dépendance supplémentaire."""
    if platform.system() != "Windows":
        return
    try:
        ctypes.windll.user32.MessageBoxW(0, message, "Jarvis — démarrage", 0x10)
    except Exception:
        pass


def _open_window() -> None:
    web_dir = Path(__file__).with_name("web")
    if not (web_dir / "index.html").exists():
        raise SystemExit("Interface absente : lance `cd ui && npm ci && npm run build`.")

    try:
        import webview
    except ImportError as exc:
        raise SystemExit("Installe l'interface desktop : pip install -e '.[desktop]'") from exc

    # Aucune page distante ne doit recevoir le pont JS. pywebview 5.x
    # n'a pas d'option d'origine : on ne transmet aucun objet Python à
    # `js_api` (aucune exploration récursive possible) et on n'enregistre que
    # les fonctions nommées de `build_bridge()`.
    settings = webview.settings
    for key, value in _SECURITY_SETTINGS.items():
        if key not in settings:
            LOG.warning("Réglage pywebview indisponible : %s", key)
            continue
        settings[key] = value

    # Refus explicite du repli MSHTML : l'interface et le pont reposent sur
    # WebView2. Le garde est installé avant create_window(), donc avant que
    # pywebview n'abonne ses propres gestionnaires de navigation.
    if platform.system() == "Windows" and not install_webview_guard():
        raise SystemExit(
            "WebView2 / Edge Chromium indisponible : installe le Runtime WebView2 "
            "et pythonnet. Aucun repli MSHTML n'est autorisé."
        )

    api = DesktopApi()
    bridge = build_bridge(api)
    window_kwargs: dict[str, Any] = {
        "title": "JARVIS // Assistant local",
        "url": str(web_dir / "index.html"),
        "js_api": None,
        "width": 1360,
        "height": 860,
        "min_size": (960, 640),
        "background_color": "#080A0F",
        "confirm_close": True,
    }
    window = webview.create_window(**window_kwargs)
    api._attach_window(window)
    try:
        window.expose(*bridge.values())
    except AttributeError as exc:
        raise SystemExit("pywebview >= 5 requis : Window.expose() est absent.") from exc

    def cleanup() -> None:
        api.shutdown()

    window.events.closed += cleanup
    # Le serveur HTTP loopback est indispensable : les modules ES du build ne
    # peuvent pas être chargés depuis file://. `http_server` appartient à
    # `webview.start()` en pywebview 5.x, pas à `create_window()`.
    start_kwargs: dict[str, Any] = {"debug": False, "http_server": True}
    if platform.system() == "Windows":
        start_kwargs["gui"] = "edgechromium"
    webview.start(**start_kwargs)


def main() -> None:
    log_path = _configure_logging()
    LOG.info("Démarrage de Jarvis %s (Python %s)", __version__, platform.python_version())
    try:
        _open_window()
    except SystemExit as exc:
        LOG.warning("Arrêt au démarrage : %s", exc)
        _show_error(f"{exc}\n\nJournal : {log_path or 'indisponible'}")
        raise
    except Exception:
        LOG.exception("Échec au démarrage")
        _show_error(
            "Jarvis n'a pas pu démarrer.\n\n"
            f"Consulte le journal : {log_path or 'indisponible'}."
        )
        raise


if __name__ == "__main__":
    main()
