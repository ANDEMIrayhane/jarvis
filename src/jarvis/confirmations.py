"""Registre de jetons de confirmation à usage unique.

Le registre est partagé entre le pont (opérations durables) et le moteur
conversationnel (actions proposées) : un même jeton ne peut servir qu'une fois
et reste lié à une action et à une cible. Un booléen venant du JavaScript n'est
jamais une preuve de confirmation.
"""

from __future__ import annotations

from secrets import token_urlsafe
from threading import Lock
from time import monotonic
from typing import Any


class ConfirmationRegistry:
    MAX_TOKENS = 64

    def __init__(self, ttl: float = 300.0) -> None:
        self.ttl = float(ttl)
        self._lock = Lock()
        self._tokens: dict[str, tuple[str, float]] = {}

    def issue(self, fingerprint: str) -> str:
        token = token_urlsafe(24)
        now = monotonic()
        with self._lock:
            self._tokens = {
                key: entry for key, entry in self._tokens.items() if entry[1] > now
            }
            while len(self._tokens) >= self.MAX_TOKENS:
                self._tokens.pop(next(iter(self._tokens)))
            self._tokens[token] = (fingerprint, now + self.ttl)
        return token

    def consume(self, token: Any, fingerprint: str) -> bool:
        if not isinstance(token, str) or not token or len(token) > 128:
            return False
        with self._lock:
            entry = self._tokens.get(token)
            if entry is None:
                return False
            expected, expiry = entry
            if expected != fingerprint or expiry <= monotonic():
                return False
            del self._tokens[token]
            return True
