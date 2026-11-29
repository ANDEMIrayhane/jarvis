"""Politique de navigation de la fenêtre locale.

pywebview 5.4 n'a pas d'option `ALLOWED_ORIGINS` : l'isolation ne peut pas être
délégée à un réglage. Deux mécanismes réels sont utilisés :

1. le pont est enregistré nom par nom avec `Window.expose()` (voir `bridge.py`)
   et aucun objet Python n'est transmis à pywebview ;
2. le moteur Edge Chromium est abonné à l'événement `NavigationStarting` :
   toute navigation hors de l'origine loopback du serveur local est annulée,
   et toute demande de nouvelle fenêtre est refusée.

Les fonctions de politique sont pures et testables sur n'importe quelle
plateforme. L'installation du garde est un patch de la classe `EdgeChrome`
avant la création de la fenêtre, donc avant que pywebview ne lie l'événement.
"""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlsplit

LOG = logging.getLogger("jarvis.navigation")

_ALLOWED_SCHEMES = frozenset({"http"})
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_EMPTY_PAGES = frozenset({"about:blank", "about:srcdoc"})


def is_safe_target(target: Any, origin: str | None) -> bool:
    """Vrai si `target` reste sur l'origine locale, ou est une page vide.

    `origin` est le préfixe fourni par pywebview, par exemple
    `http://127.0.0.1:42317/`. Sans origine connue, tout est refusé : une
    fenêtre dont on ne connaît pas la provenance n'a aucun droit de
    navigation. Les URL `file:`, `data:`, `javascript:` et les hôtes distants
    sont refusés, y compris avec un port ou des identifiants forgés.
    """
    value = str(target or "").strip()
    if value.casefold() in _EMPTY_PAGES:
        return True
    if not origin:
        return False
    try:
        candidate = urlsplit(value)
        allowed = urlsplit(str(origin))
        candidate_port = candidate.port
        allowed_port = allowed.port
    except ValueError:
        return False
    if candidate.scheme.casefold() not in _ALLOWED_SCHEMES:
        return False
    if candidate.username is not None or candidate.password is not None:
        return False
    if candidate.hostname not in _LOOPBACK_HOSTS:
        return False
    if candidate.hostname != allowed.hostname or candidate_port != allowed_port:
        return False
    return True


def install_navigation_guard(edge_module: Any) -> bool:
    """Patche `EdgeChrome` pour refuser les navigations hors origine.

    Retourne `False` si le module Edge Chromium de pywebview est absent ou déjà
    protégé. Le patch est idempotent : deux appels ne créent pas deux gardes.
    """
    chrome = getattr(edge_module, "EdgeChrome", None)
    if chrome is None or getattr(chrome, "_jarvis_navigation_guard", False):
        return False

    def on_navigation_start(self: Any, sender: Any, args: Any) -> None:
        uri = str(args.get_Uri() or "")
        origin = getattr(self.pywebview_window, "_url_prefix", None)
        if is_safe_target(uri, origin):
            return
        try:
            args.set_Cancel(True)
        except Exception:  # pragma: no cover - API .NET indisponible en test
            LOG.error("Impossible d'annuler la navigation")
        LOG.warning("Navigation refusée : cible hors de l'origine locale")

    def on_new_window_request(self: Any, sender: Any, args: Any) -> None:
        uri = str(args.get_Uri() or "")
        origin = getattr(self.pywebview_window, "_url_prefix", None)
        try:
            args.set_Handled(True)
        except Exception:  # pragma: no cover - API .NET indisponible en test
            LOG.error("Impossible de traiter la demande de fenêtre")
        if uri.casefold() not in _EMPTY_PAGES and is_safe_target(uri, origin):
            try:
                self.load_url(uri)
            except Exception:  # pragma: no cover - API .NET indisponible en test
                LOG.error("Chargement de la nouvelle fenêtre impossible")
        else:
            LOG.warning("Nouvelle fenêtre refusée : cible hors de l'origine locale")

    chrome.on_navigation_start = on_navigation_start
    chrome.on_new_window_request = on_new_window_request
    chrome._jarvis_navigation_guard = True
    return True


def install_webview_guard() -> bool:
    """Installe le garde sur pywebview ; `False` si Edge Chromium est absent."""
    try:
        from webview.platforms import edgechromium
    except Exception as exc:  # pythonnet/WebView2 absent
        LOG.error("Edge Chromium indisponible : %s", type(exc).__name__)
        return False
    return install_navigation_guard(edgechromium)
