"""
server.py
---------
MCP (Model Context Protocol) server — entry point.
Communicates via JSON-RPC 2.0 over stdio (standard MCP transport).

Exposed MCP Tools:
  • run_query(prompt)      — NL → SQL → execute → return results
  • get_schema()           — Return full schema as structured JSON
  • explain_query(prompt)  — Generate and explain SQL without running it
  • get_history()          — Return recent query history
  • refresh_schema()       — Force re-read schema from DB

Run with:
    python server.py
"""

import json
import sys
import logging
from typing import Any

import mcp.server.stdio
import mcp.types as types
from mcp.server import Server, NotificationOptions
from mcp.server.models import InitializationOptions

from config_loader import get_config
from db import test_connection
from schema_reader import get_schema, refresh_schema as do_refresh_schema
from nlp_to_sql import natural_language_to_sql, explain_natural_language_query, CannotAnswerError
from query_executor import run_sql
from query_history import cache_get, cache_set, record, get_history

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stderr)],
)
log = logging.getLogger("mcp-db-server")

# ── Server instance ───────────────────────────────────────────────────────────
app = Server("mcp-database-server")


# ── Tool definitions ──────────────────────────────────────────────────────────

@app.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="run_query",
            description=(
                "Convert a natural language question to SQL using a local Ollama model, then execute it. "
                "REQUIRES Ollama + llama3 running locally. "
                "If Ollama is unavailable, use get_schema() then run_sql() instead — "
                "write the SQL yourself and call run_sql with it directly."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "Your natural language question about the database.",
                    }
                },
                "required": ["prompt"],
            },
        ),
        types.Tool(
            name="get_schema",
            description=(
                "Return the full database schema including all tables, columns, "
                "data types, and key information. Useful for understanding what data is available."
            ),
            inputSchema={
                "type": "object",
                "properties": {},
                "required": [],
            },
        ),
        types.Tool(
            name="explain_query",
            description=(
                "Generate the SQL query for a natural language question and provide a "
                "plain-English explanation — without executing the query. "
                "Use this to preview or understand what query would be run."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "Your natural language question about the database.",
                    }
                },
                "required": ["prompt"],
            },
        ),
        types.Tool(
            name="get_history",
            description="Return the most recent query history (up to 20 entries).",
            inputSchema={
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Number of history entries to return (default: 10, max: 50).",
                        "default": 10,
                    }
                },
                "required": [],
            },
        ),
        types.Tool(
            name="refresh_schema",
            description=(
                "Force a re-read of the database schema. "
                "Use this after adding new tables or columns."
            ),
            inputSchema={
                "type": "object",
                "properties": {},
                "required": [],
            },
        ),
        types.Tool(
            name="run_sql",
            description=(
                "Execute a raw SQL query directly against the database. "
                "Use this when you have already written the SQL yourself (e.g. after calling get_schema). "
                "Only SELECT / SHOW / DESCRIBE / EXPLAIN queries are allowed by default. "
                "Example: SELECT SUM(total_amount) FROM sales WHERE YEAR(sale_date) = YEAR(CURDATE());"
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "sql": {
                        "type": "string",
                        "description": "The raw SQL query to execute.",
                    }
                },
                "required": ["sql"],
            },
        ),
    ]


# ── Tool handlers ─────────────────────────────────────────────────────────────

@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    try:
        result = await _dispatch(name, arguments)
    except Exception as exc:
        log.exception("Unhandled error in tool '%s'", name)
        result = {"error": str(exc)}

    return [types.TextContent(type="text", text=json.dumps(result, indent=2, default=str))]


async def _dispatch(name: str, args: dict) -> Any:
    # ── run_query ─────────────────────────────────────────────────────────────
    if name == "run_query":
        prompt = args.get("prompt", "").strip()
        if not prompt:
            return {"error": "prompt is required."}

        # Check cache first
        cached = cache_get(prompt)
        if cached:
            log.info("Cache hit for prompt: %s", prompt)
            cached["cached"] = True
            return cached

        log.info("run_query: %s", prompt)
        try:
            sql = natural_language_to_sql(prompt)
        except CannotAnswerError as exc:
            return {"error": str(exc)}

        result = run_sql(sql)
        record(prompt, sql, result)

        if result["success"]:
            cache_set(prompt, result)

        return result

    # ── get_schema ────────────────────────────────────────────────────────────
    elif name == "get_schema":
        log.info("get_schema called")
        schema = get_schema()
        return {
            "tables": list(schema.keys()),
            "schema": schema,
            "table_count": len(schema),
        }

    # ── explain_query ─────────────────────────────────────────────────────────
    elif name == "explain_query":
        prompt = args.get("prompt", "").strip()
        if not prompt:
            return {"error": "prompt is required."}

        log.info("explain_query: %s", prompt)
        try:
            return explain_natural_language_query(prompt)
        except CannotAnswerError as exc:
            return {"error": str(exc)}

    # ── get_history ───────────────────────────────────────────────────────────
    elif name == "get_history":
        limit = min(int(args.get("limit", 10)), 50)
        entries = get_history(limit=limit)
        return {"entries": entries, "count": len(entries)}

    # ── refresh_schema ────────────────────────────────────────────────────────
    elif name == "refresh_schema":
        log.info("refresh_schema called")
        schema = do_refresh_schema()
        return {
            "message": f"Schema refreshed. Found {len(schema)} tables.",
            "tables": list(schema.keys()),
        }

    # ── run_sql ───────────────────────────────────────────────────────────────
    elif name == "run_sql":
        sql = args.get("sql", "").strip()
        if not sql:
            return {"error": "sql is required."}
        log.info("run_sql: %s", sql)
        result = run_sql(sql)
        record(sql, sql, result)   # store in history (prompt = sql in this case)
        if result["success"]:
            cache_set(sql, result)
        return result

    else:
        return {"error": f"Unknown tool: {name}"}


# ── Startup ───────────────────────────────────────────────────────────────────

async def main() -> None:
    cfg = get_config()
    log.info("MCP Database Server starting...")
    log.info("Provider: %s | Model: %s", cfg.ai_provider.provider, cfg.ai_provider.model)
    log.info(
        "Database: %s@%s:%s/%s",
        cfg.database.username,
        cfg.database.host,
        cfg.database.port,
        cfg.database.database,
    )

    # Test DB connection on startup
    if test_connection():
        log.info("✅ Database connection successful.")
        # Pre-warm schema cache only if DB is reachable
        try:
            schema = get_schema()
            log.info("📐 Schema loaded: %d tables found.", len(schema))
        except Exception as exc:
            log.warning("Could not pre-load schema: %s", exc)
    else:
        log.warning(
            "⚠️  Cannot connect to MySQL — server will start but queries will fail. "
            "Check host/port/credentials in tools.yaml."
        )

    # Run MCP server over stdio
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="mcp-database-server",
                server_version="1.0.0",
                capabilities=app.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
