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
from .bridge import DesktopApi

LOG = logging.getLogger("jarvis.desktop")
_STARTUP_HANDLER = "_jarvis_startup_handler"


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

    # Aucune page distante ne doit recevoir le pont JS : seules les pages
    # chargées depuis Python (notre index local) obtiennent window.pywebview.api.
    for key, value in {
        "ALLOWED_ORIGINS": [],
        "ALLOW_DOWNLOADS": False,
        "OPEN_EXTERNAL_LINKS_IN_BROWSER": False,
        "OPEN_DEVTOOLS_IN_DEBUG": False,
    }.items():
        try:
            webview.settings[key] = value
        except (AttributeError, KeyError):
            LOG.warning("Réglage pywebview indisponible : %s", key)

    api = DesktopApi()
    window_kwargs: dict[str, Any] = {
        "title": "JARVIS // Assistant local",
        "url": str(web_dir / "index.html"),
        "js_api": api,
        "width": 1360,
        "height": 860,
        "min_size": (960, 640),
        "background_color": "#080A0F",
        "confirm_close": True,
    }
    try:
        # Serveur local intégré : les modules ES du build ne peuvent pas être
        # chargés depuis file:// (CORS) et l'origine reste loopback, sans API
        # exposée aux pages tierces.
        window = webview.create_window(**window_kwargs, http_server=True)
    except TypeError:
        LOG.warning("Serveur local pywebview indisponible ; repli en file://")
        window = webview.create_window(**window_kwargs)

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
