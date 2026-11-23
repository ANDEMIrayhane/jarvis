from __future__ import annotations

from dataclasses import dataclass
import os


class ConfigurationError(ValueError):
    """Configuration absente ou invalide."""


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    allowed_user_ids: frozenset[int]
    timezone: str = "Africa/Porto-Novo"

    @classmethod
    def from_env(cls) -> "Settings":
        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        if not token:
            raise ConfigurationError("TELEGRAM_BOT_TOKEN est obligatoire.")

        raw_ids = os.getenv("TELEGRAM_ALLOWED_USER_IDS", "").strip()
        if not raw_ids:
            raise ConfigurationError("TELEGRAM_ALLOWED_USER_IDS est obligatoire.")
        try:
            ids = frozenset(int(value.strip()) for value in raw_ids.split(",") if value.strip())
        except ValueError as exc:
            raise ConfigurationError("TELEGRAM_ALLOWED_USER_IDS doit contenir des entiers séparés par des virgules.") from exc
        if not ids:
            raise ConfigurationError("La liste Telegram autorisée ne peut pas être vide.")

        return cls(
            telegram_bot_token=token,
            allowed_user_ids=ids,
            timezone=os.getenv("JARVIS_TIMEZONE", "Africa/Porto-Novo").strip() or "Africa/Porto-Novo",
        )
