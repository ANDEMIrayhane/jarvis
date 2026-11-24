"""Coffre système pour les clés API. Aucune clé n'écrite dans un fichier du projet."""

from __future__ import annotations

SERVICE = "jarvis-assistant"


class CredentialStore:
    def save(self, provider: str, api_key: str) -> bool:
        key = api_key.strip()
        if not key or len(key) > 512:
            return False
        try:
            import keyring

            keyring.set_password(SERVICE, provider.casefold(), key)
            return True
        except Exception:
            return False

    def get(self, provider: str) -> str | None:
        try:
            import keyring

            return keyring.get_password(SERVICE, provider.casefold())
        except Exception:
            return None

    def delete(self, provider: str) -> bool:
        try:
            import keyring

            keyring.delete_password(SERVICE, provider.casefold())
            return True
        except Exception:
            return False
