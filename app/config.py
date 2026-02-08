"""
Application configuration from environment variables.
No extra dependency; uses os.environ with sensible defaults.
"""

import os
from dataclasses import dataclass
from typing import Optional


def _get_int(key: str, default: int) -> int:
    raw = os.environ.get(key)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _get_bool(key: str, default: bool) -> bool:
    raw = os.environ.get(key)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment."""

    port: int
    log_level: str
    no_ssl_verify: bool
    ca_bundle: Optional[str]
    default_voice: str
    max_text_length: int

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            port=_get_int("PORT", 8000),
            log_level=os.environ.get("LOG_LEVEL", "info").strip().lower(),
            # Default True so dev behind VPN works without setting env; set NO_SSL_VERIFY=0 for production.
            no_ssl_verify=_get_bool("NO_SSL_VERIFY", True),
            ca_bundle=os.environ.get("CA_BUNDLE") or None,
            default_voice=os.environ.get("DEFAULT_VOICE", "en-US-JennyNeural").strip()
            or "en-US-JennyNeural",
            max_text_length=_get_int("MAX_TEXT_LENGTH", 5000),
        )


def get_settings() -> Settings:
    """Return application settings (from env)."""
    return Settings.from_env()
