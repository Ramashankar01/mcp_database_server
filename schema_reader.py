"""
schema_reader.py
----------------
Automatically discovers the database schema (tables, columns, types, keys).
Builds a compact schema string suitable for injection into LLM prompts.
"""

import threading
from typing import Any, Dict, List, Optional

from db import execute_query

# In-memory schema cache — invalidated manually or on restart
_schema_cache: Optional[Dict[str, Any]] = None
_schema_lock = threading.Lock()


def refresh_schema() -> Dict[str, Any]:
    """
    Re-read the full schema from the database and update the cache.
    Returns the schema dict.
    """
    global _schema_cache

    # Get all table names
    tables_result = execute_query("SHOW TABLES")
    table_names: List[str] = [row[0] for row in tables_result["rows"]]

    schema: Dict[str, List[Dict[str, str]]] = {}

    for table in table_names:
        desc_result = execute_query(f"DESCRIBE `{table}`")
        columns = []
        for row in desc_result["rows"]:
            # DESCRIBE columns: Field, Type, Null, Key, Default, Extra
            columns.append(
                {
                    "column": row[0],
                    "type": row[1],
                    "nullable": row[2],
                    "key": row[3],       # PRI / MUL / UNI / ""
                    "default": row[4],
                    "extra": row[5],
                }
            )
        schema[table] = columns

    with _schema_lock:
        _schema_cache = schema

    return schema


def get_schema() -> Dict[str, Any]:
    """Return cached schema, loading it on first call."""
    global _schema_cache
    if _schema_cache is None:
        refresh_schema()
    return _schema_cache  # type: ignore[return-value]


def get_schema_as_text() -> str:
    """
    Format the schema as a compact, LLM-friendly text block.

    Example output:
        Table: orders
          - id (int, PRI, NOT NULL)
          - customer_id (int, MUL, NOT NULL)
          - amount (decimal(10,2), nullable)
          - created_at (datetime, NOT NULL)
    """
    schema = get_schema()
    lines: List[str] = []

    for table, columns in schema.items():
        lines.append(f"Table: {table}")
        for col in columns:
            nullable = "nullable" if col["nullable"] == "YES" else "NOT NULL"
            key_flag = f", {col['key']}" if col["key"] else ""
            extra = f", {col['extra']}" if col["extra"] else ""
            lines.append(f"  - {col['column']} ({col['type']}{key_flag}, {nullable}{extra})")
        lines.append("")  # blank line between tables

    return "\n".join(lines).strip()
