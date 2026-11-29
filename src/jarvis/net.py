"""Utilitaires réseau partagés, sans dépendance externe.

Le mode hors ligne n'autorise que le loopback. La vérification passe par
`ipaddress` : une simple comparaison de préfixe texte accepterait à tort
`127.attacker.tld` comme une adresse locale. Les redirections sont revérifiées
à chaque saut, sinon un service local pourrait renvoyer le prompt vers un
serveur distant.
"""

from __future__ import annotations

from ipaddress import ip_address
from typing import Any
from urllib import request
from urllib.error import URLError
from urllib.parse import urlparse

_SCHEMES = {"http", "https"}
_LOCAL_NAMES = {"localhost"}


def _host(url: str) -> str | None:
    """Hôte normalisé d'une URL HTTP(S), ou None si l'URL est inacceptable."""
    try:
        parsed = urlparse(str(url))
    except (TypeError, ValueError):
        return None
    if parsed.scheme.casefold() not in _SCHEMES:
        return None
    if parsed.username is not None or parsed.password is not None:
        return None
    host = (parsed.hostname or "").strip("[]").casefold().rstrip(".")
    return host or None


def is_loopback(url: str) -> bool:
    """Vrai uniquement pour localhost, 127.0.0.0/8 ou ::1."""
    host = _host(url)
    if host is None:
        return False
    if host in _LOCAL_NAMES:
        return True
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


def is_http_url(url: str) -> bool:
    """Vrai pour une URL HTTP(S) sans identifiants, locale ou distante."""
    return _host(url) is not None


def _allowed(url: str, allow_remote: bool) -> bool:
    return is_loopback(url) or (bool(allow_remote) and is_http_url(url))


class GuardedRedirect(request.HTTPRedirectHandler):
    """Refuse toute redirection qui sortirait du périmètre autorisé."""

    def __init__(self, allow_remote: bool = False) -> None:
        self.allow_remote = bool(allow_remote)

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _allowed(newurl, self.allow_remote):
            raise URLError("Redirection refusée : cible hors du périmètre autorisé.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def urlopen_allowed(
    url: str,
    *,
    allow_remote: bool = False,
    data: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 20,
):
    """Ouvre une URL en appliquant la même politique à la cible et aux sauts."""
    if not _allowed(url, allow_remote):
        raise URLError("Adresse refusée : cible hors du périmètre autorisé.")
    handlers: list[Any] = []
    if not allow_remote:
        # Un ProxyHandler par défaut envoie même 127.0.0.1 au proxy HTTP de
        # l'environnement : le contrôle d'URL serait alors contourné. En mode
        # hors ligne, aucun proxy n'est installé.
        handlers.append(request.ProxyHandler({}))
    handlers.append(GuardedRedirect(allow_remote))
    opener = request.build_opener(*handlers)
    req = request.Request(
        url,
        data=data,
        headers=dict(headers or {}),
        method="POST" if data is not None else "GET",
    )
    return opener.open(req, timeout=timeout)


__all__ = ["is_loopback", "is_http_url", "urlopen_allowed", "GuardedRedirect"]
