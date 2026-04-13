"""
safety.py
---------
Validates SQL queries before execution.
Blocks destructive operations unless explicitly permitted in tools.yaml.
"""

import re
from typing import List
from config_loader import get_config

# Operations that are always dangerous and never allowed
ALWAYS_BLOCKED: List[str] = ["DROP", "TRUNCATE", "GRANT", "REVOKE", "ALTER"]

# Write operations blocked by default but can be unlocked via tools.yaml
DEFAULT_BLOCKED_WRITE: List[str] = ["DELETE", "UPDATE", "INSERT", "CREATE"]


class SafetyError(Exception):
    """Raised when a query fails the safety check."""
    pass


def _extract_first_keyword(sql: str) -> str:
    """Extract the first SQL keyword from a query string."""
    # Strip comments and whitespace
    sql_clean = re.sub(r"--[^\n]*", "", sql)       # inline comments
    sql_clean = re.sub(r"/\*.*?\*/", "", sql_clean, flags=re.DOTALL)  # block comments
    tokens = sql_clean.strip().split()
    return tokens[0].upper() if tokens else ""


def validate_query(sql: str) -> None:
    """
    Raise SafetyError if the query contains any blocked operations.
    This checks both the first keyword and scans for dangerous patterns inside
    the full statement (e.g. subqueries with DROP).
    """
    config = get_config()
    allowed_writes: List[str] = config.safety.allowed_write_operations
    select_only: bool = config.safety.allow_select_only

    first_keyword = _extract_first_keyword(sql)

    # ── Always-blocked operations ─────────────────────────────────────────────
    for blocked in ALWAYS_BLOCKED:
        pattern = rf"\b{blocked}\b"
        if re.search(pattern, sql, re.IGNORECASE):
            raise SafetyError(
                f"Operation '{blocked}' is permanently blocked for safety. "
                "This action cannot be enabled via configuration."
            )

    # ── Write operations (configurable) ──────────────────────────────────────
    if select_only:
        for op in DEFAULT_BLOCKED_WRITE:
            if op in allowed_writes:
                continue  # user explicitly unlocked this operation
            pattern = rf"\b{op}\b"
            if re.search(pattern, sql, re.IGNORECASE):
                raise SafetyError(
                    f"Operation '{op}' is blocked. "
                    f"To enable it, add '{op}' to 'safety.allowed_write_operations' in tools.yaml."
                )

    # ── Must start with a known statement ────────────────────────────────────
    allowed_starts = {"SELECT", "SHOW", "DESCRIBE", "EXPLAIN", "WITH", "CALL"}
    if select_only:
        allowed_starts.update(allowed_writes)

    if first_keyword and first_keyword not in allowed_starts:
        raise SafetyError(
            f"Statement type '{first_keyword}' is not permitted. "
            "Only SELECT / SHOW / DESCRIBE / EXPLAIN / WITH / CALL are allowed by default."
        )
