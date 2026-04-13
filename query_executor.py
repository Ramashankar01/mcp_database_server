"""
query_executor.py
-----------------
Orchestrates the full pipeline: validate → execute → return structured results.
"""

from typing import Any, Dict

from safety import validate_query, SafetyError
from db import execute_query
from config_loader import get_config


def run_sql(sql: str) -> Dict[str, Any]:
    """
    Validate and execute a SQL query.
    Returns structured results or a structured error dict.

    Returns on success:
        {
            "success": True,
            "sql": "SELECT ...",
            "columns": [...],
            "rows": [[...], ...],
            "row_count": int,
            "execution_time_ms": float,
        }

    Returns on error:
        {
            "success": False,
            "sql": "...",
            "error": "Human-readable error message",
        }
    """
    sql = sql.strip()

    # Safety check first
    try:
        validate_query(sql)
    except SafetyError as exc:
        return {
            "success": False,
            "sql": sql,
            "error": f"🚫 Safety violation: {exc}",
        }

    # Execute
    try:
        max_rows = get_config().safety.max_rows_returned
        result = execute_query(sql, max_rows=max_rows)
        return {
            "success": True,
            "sql": sql,
            **result,
        }
    except RuntimeError as exc:
        return {
            "success": False,
            "sql": sql,
            "error": f"❌ Query failed: {exc}",
        }
