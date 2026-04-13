"""
config_loader.py
----------------
Loads and validates the tools.yaml configuration file.
Falls back to environment variables if YAML values are placeholders or missing.
"""

import os
import yaml
from dotenv import load_dotenv
from dataclasses import dataclass, field
from typing import List, Optional

load_dotenv()

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "tools.yaml")


@dataclass
class DatabaseConfig:
    host: str
    port: int
    username: str
    password: str
    database: str
    pool_size: int = 5
    connection_timeout: int = 30


@dataclass
class AIProviderConfig:
    provider: str           # openai | anthropic | ollama
    model: str
    api_key: Optional[str] = None
    ollama_base_url: str = "http://localhost:11434"


@dataclass
class SafetyConfig:
    allow_select_only: bool = True
    allowed_write_operations: List[str] = field(default_factory=list)
    max_rows_returned: int = 500


@dataclass
class CacheConfig:
    enabled: bool = True
    ttl_seconds: int = 300
    max_history_entries: int = 100


@dataclass
class AppConfig:
    database: DatabaseConfig
    ai_provider: AIProviderConfig
    safety: SafetyConfig
    cache: CacheConfig


def _env_or(value: str, env_key: str, default: str = "") -> str:
    """Return env var if the yaml value looks like a placeholder or is empty."""
    placeholders = {"your_password", "your_db_name", "sk-your-key-here", "", None}
    if value in placeholders:
        return os.environ.get(env_key, default)
    return value


def load_config(path: str = CONFIG_PATH) -> AppConfig:
    """Parse tools.yaml and return a validated AppConfig object."""
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Configuration file not found: {path}\n"
            "Please create tools.yaml (see tools.yaml.example or the README)."
        )

    with open(path, "r") as f:
        raw = yaml.safe_load(f)

    # ── Database ──────────────────────────────────────────────────────────────
    db_raw = raw.get("database", {})
    db = DatabaseConfig(
        host=_env_or(db_raw.get("host", ""), "DB_HOST", "localhost"),
        port=int(db_raw.get("port", 3306)),
        username=_env_or(db_raw.get("username", ""), "DB_USER", "root"),
        password=_env_or(db_raw.get("password", ""), "DB_PASSWORD", ""),
        database=_env_or(db_raw.get("database", ""), "DB_NAME", ""),
        pool_size=int(db_raw.get("pool_size", 5)),
        connection_timeout=int(db_raw.get("connection_timeout", 30)),
    )

    if not db.database:
        raise ValueError(
            "Database name is required. Set 'database.database' in tools.yaml "
            "or set the DB_NAME environment variable."
        )

    # ── AI Provider ───────────────────────────────────────────────────────────
    ai_raw = raw.get("ai_provider", {})
    provider = ai_raw.get("provider", "openai").lower()
    api_key = _env_or(ai_raw.get("api_key", ""), "AI_API_KEY", "")

    if provider in ("openai", "anthropic") and not api_key:
        raise ValueError(
            f"API key required for provider '{provider}'. "
            "Set 'ai_provider.api_key' in tools.yaml or set the AI_API_KEY env var."
        )

    ai = AIProviderConfig(
        provider=provider,
        model=ai_raw.get("model", "gpt-4o"),
        api_key=api_key or None,
        ollama_base_url=ai_raw.get("ollama_base_url", "http://localhost:11434"),
    )

    # ── Safety ────────────────────────────────────────────────────────────────
    safety_raw = raw.get("safety", {})
    safety = SafetyConfig(
        allow_select_only=safety_raw.get("allow_select_only", True),
        allowed_write_operations=[
            op.upper() for op in safety_raw.get("allowed_write_operations", [])
        ],
        max_rows_returned=int(safety_raw.get("max_rows_returned", 500)),
    )

    # ── Cache ─────────────────────────────────────────────────────────────────
    cache_raw = raw.get("cache", {})
    cache = CacheConfig(
        enabled=cache_raw.get("enabled", True),
        ttl_seconds=int(cache_raw.get("ttl_seconds", 300)),
        max_history_entries=int(cache_raw.get("max_history_entries", 100)),
    )

    return AppConfig(database=db, ai_provider=ai, safety=safety, cache=cache)


# Singleton — loaded once at import time by other modules
_config: Optional[AppConfig] = None


def get_config() -> AppConfig:
    global _config
    if _config is None:
        _config = load_config()
    return _config
