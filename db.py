"""
db.py
-----
MySQL connection pool manager.
Provides a thread-safe pool of connections that are reused across requests.
"""

import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import mysql.connector
from mysql.connector import pooling, Error as MySQLError

from config_loader import get_config

_pool: Optional[pooling.MySQLConnectionPool] = None
_pool_lock = threading.Lock()


def _get_pool() -> pooling.MySQLConnectionPool:
    """Lazily initialize the connection pool on first use."""
    global _pool
    if _pool is not None:
        return _pool

    with _pool_lock:
        if _pool is not None:  # double-checked locking
            return _pool

        cfg = get_config().database
        _pool = pooling.MySQLConnectionPool(
            pool_name="mcp_pool",
            pool_size=cfg.pool_size,
            pool_reset_session=True,
            host=cfg.host,
            port=cfg.port,
            user=cfg.username,
            password=cfg.password,
            database=cfg.database,
            connection_timeout=cfg.connection_timeout,
            autocommit=True,
            charset="utf8mb4",
        )
    return _pool


def test_connection() -> bool:
    """Return True if the database is reachable, False otherwise."""
    import logging
    log = logging.getLogger("mcp-db-server")
    try:
        conn = _get_pool().get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()          # MUST consume result before closing (mysql-connector v9)
        cursor.close()
        conn.close()
        return True
    except Exception as exc:
        log.error("DB connection test failed: %s: %s", type(exc).__name__, exc)
        return False


def execute_query(
    sql: str,
    params: Optional[Tuple] = None,
    max_rows: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Execute a SQL query and return structured results.

    Returns:
        {
            "columns": ["col1", "col2", ...],
            "rows": [[val, val], ...],
            "row_count": int,
            "execution_time_ms": float,
        }
    """
    if max_rows is None:
        max_rows = get_config().safety.max_rows_returned

    conn = _get_pool().get_connection()
    try:
        cursor = conn.cursor()
        start = time.perf_counter()
        cursor.execute(sql, params or ())
        elapsed_ms = (time.perf_counter() - start) * 1000

        columns: List[str] = (
            [desc[0] for desc in cursor.description] if cursor.description else []
        )

        # Fetch up to max_rows rows; convert non-serializable types
        raw_rows = cursor.fetchmany(max_rows) if max_rows > 0 else cursor.fetchall()
        rows: List[List[Any]] = []
        for row in raw_rows:
            cleaned = []
            for val in row:
                if hasattr(val, "isoformat"):          # datetime / date
                    cleaned.append(val.isoformat())
                elif isinstance(val, (bytes, bytearray)):
                    cleaned.append(val.decode("utf-8", errors="replace"))
                else:
                    cleaned.append(val)
            rows.append(cleaned)

        cursor.close()
        return {
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
            "execution_time_ms": round(elapsed_ms, 2),
        }

    except MySQLError as exc:
        raise RuntimeError(_friendly_mysql_error(exc)) from exc
    finally:
        conn.close()


def _friendly_mysql_error(exc: MySQLError) -> str:
    """Convert raw MySQL errors into readable messages."""
    code = exc.errno
    msg = str(exc.msg)

    known = {
        1045: "Access denied — check your username and password in tools.yaml.",
        1049: "Unknown database — make sure the database name is correct in tools.yaml.",
        2003: "Cannot connect to MySQL server — is the server running and the host/port correct?",
        1146: f"Table not found: {msg}",
        1054: f"Column not found: {msg}",
        1064: f"SQL syntax error: {msg}",
    }
    return known.get(code, f"MySQL Error {code}: {msg}")
