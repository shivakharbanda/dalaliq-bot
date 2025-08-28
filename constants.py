# constants.py
# Centralized configuration loader for the bot.
# Usage:
#   from constants import CONSTANTS
#   token = CONSTANTS.BOT_TOKEN

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


class ConfigError(RuntimeError):
    """Raised when a required configuration value is missing or invalid."""


def _get_env(
    name: str,
    *,
    required: bool = False,
    default: str | None = None,
    cast: type = str,
) -> str | int | float | bool | None:
    """Fetch and optionally cast an environment variable."""
    raw = os.environ.get(name)

    if raw is None or raw == "":
        if required and default is None:
            raise ConfigError(f"Missing required environment variable: {name}")
        return default

    if cast is str:
        return raw

    if cast is bool:
        val = raw.strip().lower()
        if val in {"1", "true", "t", "yes", "y", "on"}:
            return True
        if val in {"0", "false", "f", "no", "n", "off"}:
            return False
        raise ConfigError(f"Invalid boolean for {name}: {raw!r}")

    try:
        return cast(raw)
    except Exception as e:
        raise ConfigError(f"Failed to cast {name} to {cast.__name__}: {raw!r}") from e


@dataclass(frozen=True)
class Constants:
    """All app constants live here. Add new fields as needed."""
    BOT_TOKEN: str

    @classmethod
    def load(cls) -> "Constants":
        return cls(
            BOT_TOKEN=_get_env("BOT_TOKEN", required=True, cast=str),
        )


# Module-level singleton. Import and use directly.
CONSTANTS = Constants.load()
