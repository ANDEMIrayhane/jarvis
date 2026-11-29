"""Configuration centralisée et validée.

Toutes les valeurs sensibles viennent de l'environnement ou du coffre
`keyring`. Aucune clé n'est stockée dans ce module ni dans un fichier suivi.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path


def default_memory_file() -> Path:
    return Path(os.getenv("APPDATA", str(Path.home()))) / "Jarvis" / "memory.json"


class ConfigurationError(ValueError):
    """Configuration absente ou invalide."""


def _boolean(value: str, default: bool = False) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "oui"} if value else default


@dataclass(frozen=True)
class Settings:
    provider: str = "ollama"
    model: str = "qwen2.5:3b"
    base_url: str = "http://127.0.0.1:11434"
    online: bool = False
    timezone: str = "Africa/Porto-Novo"
    memory_file: Path = field(default_factory=default_memory_file)
    whisper_model: str = "small"
    piper_model: Path | None = None
    telegram_token: str | None = None
    allowed_user_ids: frozenset[int] = frozenset()

    @classmethod
    def from_env(cls) -> "Settings":
        default_memory = default_memory_file()
        raw_ids = os.getenv("TELEGRAM_ALLOWED_USER_IDS", "").strip()
        try:
            user_ids = frozenset(int(item.strip()) for item in raw_ids.split(",") if item.strip())
        except ValueError as exc:
            raise ConfigurationError(
                "TELEGRAM_ALLOWED_USER_IDS doit contenir des entiers séparés par des virgules."
            ) from exc
        piper = os.getenv("JARVIS_PIPER_MODEL", "").strip()
        return cls(
            provider=os.getenv("JARVIS_PROVIDER", "ollama").strip().lower() or "ollama",
            model=os.getenv("JARVIS_MODEL", os.getenv("JARVIS_OLLAMA_MODEL", "qwen2.5:3b")).strip(),
            base_url=os.getenv("JARVIS_BASE_URL", "http://127.0.0.1:11434").strip(),
            online=_boolean(os.getenv("JARVIS_ONLINE_AI", "")),
            timezone=os.getenv("JARVIS_TIMEZONE", "Africa/Porto-Novo").strip() or "Africa/Porto-Novo",
            memory_file=Path(os.getenv("JARVIS_MEMORY_FILE", str(default_memory))),
            whisper_model=os.getenv("JARVIS_WHISPER_MODEL", "small").strip() or "small",
            piper_model=Path(piper) if piper else None,
            telegram_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip() or None,
            allowed_user_ids=user_ids,
        )

    def require_telegram(self) -> "Settings":
        if not self.telegram_token:
            raise ConfigurationError("TELEGRAM_BOT_TOKEN est obligatoire.")
        if not self.allowed_user_ids:
            raise ConfigurationError("TELEGRAM_ALLOWED_USER_IDS est obligatoire.")
        return self
