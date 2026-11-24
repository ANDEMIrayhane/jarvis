"""Utilitaires réseau partagés, sans dépendance externe."""

from __future__ import annotations

from urllib.parse import urlparse


def is_loopback(url: str) -> bool:
    """Vrai uniquement pour une adresse locale, y compris 127.x et ::1."""
    try:
        host = (urlparse(url).hostname or "").casefold()
    except ValueError:
        return False
    return host in {"localhost", "127.0.0.1", "::1"} or host.startswith("127.")
