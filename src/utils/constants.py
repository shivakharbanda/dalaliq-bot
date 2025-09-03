# utils/constants.py
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

class ConfigError(RuntimeError):
    pass

def _get_env(name: str, *, required: bool = False, default: str | None = None, cast: type = str):
    raw = os.environ.get(name)
    if raw is None or raw == "":
        if required and default is None:
            raise ConfigError(f"Missing required environment variable: {name}")
        return default if cast is str else cast(default) if default is not None else None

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
    BOT_TOKEN: str
    REDIS_URL: str
    # Free-tier controls
    FREE_DAILY_QUOTA_PER_COMMAND: int
    RATE_BURST: int           # token bucket size
    RATE_PER_MIN: float       # tokens refilled per minute
    KEY_PREFIX: str
    # API keys for research stack
    OPENAI_API_KEY: str
    TAVILY_API_KEY: str
    EXA_API_KEY: str
    SENTIMENT_API_BASE:str
    GEMINI_API_KEY:str
    GOOGLE_API_KEY:str

    LANGGRAPH_URL:str

    @classmethod
    def load(cls) -> "Constants":
        return cls(
            BOT_TOKEN=_get_env("BOT_TOKEN", required=True, cast=str),
            REDIS_URL=_get_env("REDIS_URL", required=True, cast=str),
            FREE_DAILY_QUOTA_PER_COMMAND=_get_env("FREE_DAILY_QUOTA_PER_COMMAND", default="3", cast=int),
            RATE_BURST=_get_env("RATE_BURST", default="3", cast=int),
            RATE_PER_MIN=_get_env("RATE_PER_MIN", default="1.0", cast=float),
            KEY_PREFIX=_get_env("KEY_PREFIX", default="tgsvc", cast=str),
            OPENAI_API_KEY=_get_env("OPENAI_API_KEY", required=False, cast=str),
            TAVILY_API_KEY=_get_env("TAVILY_API_KEY", required=True, cast=str),
            EXA_API_KEY=_get_env("EXA_API_KEY", required=True, cast=str),
            SENTIMENT_API_BASE=_get_env("SENTIMENT_API_BASE", required=True, cast=str),
            GEMINI_API_KEY = _get_env("GEMINI_API_KEY", required=True, cast=str),
            GOOGLE_API_KEY = _get_env("GOOGLE_API_KEY", required=True, cast=str),
            LANGGRAPH_URL = _get_env("LANGGRAPH_URL", required=True, cast=str),
        )

CONSTANTS = Constants.load()
