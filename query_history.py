"""
query_history.py
----------------
In-memory query history with optional TTL-based result caching.
Bonus feature — enabled via tools.yaml cache.enabled = true.
"""

import hashlib
import time
import threading
from collections import OrderedDict
from typing import Any, Dict, Optional

from config_loader import get_config

_history_lock = threading.Lock()

# OrderedDict preserves insertion order (used as LRU)
_history: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
_cache: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()


def _prompt_key(prompt: str) -> str:
    """Stable hash key for a prompt string."""
    return hashlib.sha256(prompt.strip().lower().encode()).hexdigest()


# ── Cache ─────────────────────────────────────────────────────────────────────

def cache_get(prompt: str) -> Optional[Dict[str, Any]]:
    """Return cached result if still valid, else None."""
    cfg = get_config().cache
    if not cfg.enabled:
        return None

    key = _prompt_key(prompt)
    with _history_lock:
        entry = _cache.get(key)
        if entry is None:
            return None
        if time.time() - entry["cached_at"] > cfg.ttl_seconds:
            del _cache[key]
            return None
        # Move to end (most recently used)
        _cache.move_to_end(key)
        return entry["result"]


def cache_set(prompt: str, result: Dict[str, Any]) -> None:
    """Store result in cache. Evicts oldest entry if at capacity."""
    cfg = get_config().cache
    if not cfg.enabled:
        return

    key = _prompt_key(prompt)
    with _history_lock:
        _cache[key] = {"result": result, "cached_at": time.time()}
        _cache.move_to_end(key)
        # Evict if over limit
        while len(_cache) > cfg.max_history_entries:
            _cache.popitem(last=False)


# ── History ───────────────────────────────────────────────────────────────────

def record(prompt: str, sql: str, result: Dict[str, Any]) -> None:
    """Record a completed query in history."""
    cfg = get_config().cache
    entry = {
        "prompt": prompt,
        "sql": sql,
        "result": result,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    key = f"{time.time():.6f}"
    with _history_lock:
        _history[key] = entry
        while len(_history) > cfg.max_history_entries:
            _history.popitem(last=False)


def get_history(limit: int = 20) -> list:
    """Return the most recent `limit` history entries."""
    with _history_lock:
        entries = list(_history.values())
    return entries[-limit:][::-1]  # newest first


def clear_history() -> None:
    """Clear all history and cache."""
    with _history_lock:
        _history.clear()
        _cache.clear()
