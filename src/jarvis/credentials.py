from __future__ import annotations

SERVICE = "jarvis-assistant"


class CredentialStore:
    """Utilise Windows Credential Manager via keyring ; aucune clé n’est écrite dans memory.json."""

    def save(self, provider: str, api_key: str) -> bool:
        if not api_key.strip():
            return False
        try:
            import keyring
            keyring.set_password(SERVICE, provider, api_key.strip())
            return True
        except Exception:
            return False

    def get(self, provider: str) -> str | None:
        try:
            import keyring
            return keyring.get_password(SERVICE, provider)
        except Exception:
            return None

    def delete(self, provider: str) -> None:
        try:
            import keyring
            keyring.delete_password(SERVICE, provider)
        except Exception:
            pass
