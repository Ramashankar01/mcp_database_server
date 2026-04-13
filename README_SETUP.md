# 🗄️ MCP Database Server — Setup & Integration Guide

A production-ready MCP server that connects your MySQL database to Claude Desktop, VS Code, Antigravity, and any other MCP-compatible AI client via natural language.

---

## 📋 Prerequisites

- Python **3.10+** ([download](https://www.python.org/downloads/))
- A running **MySQL** server (local or remote)
- An API key for **OpenAI** or **Anthropic** — OR — **Ollama** installed locally (free)

---

## 🚀 Step 1 — Install Dependencies

Open a terminal in the `c:\mcp` folder and run:

```bash
pip install -r requirements.txt
```

> **Note:** If you want to use Ollama (free/local), also install Ollama from https://ollama.ai and pull a model:
> ```bash
> ollama pull llama3
> ```

---

## ⚙️ Step 2 — Configure `tools.yaml`

Edit `c:\mcp\tools.yaml`:

```yaml
database:
  host: localhost          # Your MySQL server host
  port: 3306
  username: root           # Your MySQL username
  password: your_password  # Your MySQL password
  database: your_db_name   # The database to connect to

ai_provider:
  provider: openai         # openai | anthropic | ollama
  model: gpt-4o
  api_key: sk-...          # Your OpenAI or Anthropic API key

safety:
  allow_select_only: true  # Only SELECT queries allowed by default
```

> **Tip:** You can use environment variables instead of hardcoding credentials.
> Set `DB_PASSWORD`, `DB_NAME`, `AI_API_KEY` in your system environment.

---

## ▶️ Step 3 — Test the Server

Run the server directly to confirm it starts without errors:

```bash
cd c:\mcp
python server.py
```

You should see:
```
✅ Database connection successful.
📐 Schema loaded: X tables found.
```

Press `Ctrl+C` to stop — the server is now ready to be connected.

---

## 🤖 Step 4 — Connect to Claude Desktop

1. Open (or create) the Claude Desktop config file:
   - **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
   - **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`

2. Add this block:

```json
{
  "mcpServers": {
    "database": {
      "command": "python",
      "args": ["c:\\mcp\\server.py"],
      "cwd": "c:\\mcp"
    }
  }
}
```

3. Restart Claude Desktop.
4. You'll see a 🔌 plug icon in the chat — click it to confirm the `database` server is connected.

---

## 💻 Step 5 — Connect to VS Code

1. Install the **MCP extension** for VS Code (search: `MCP` in the extensions marketplace).

2. Open VS Code settings (`Ctrl+,`) and search for **MCP**.

3. Add a server entry:
```json
{
  "mcp.servers": [
    {
      "name": "database",
      "command": "python",
      "args": ["c:\\mcp\\server.py"],
      "cwd": "c:\\mcp"
    }
  ]
}
```

4. Reload VS Code. The MCP server will appear in the MCP panel.

---

## 🌌 Step 6 — Connect to Antigravity

Antigravity automatically detects MCP servers defined in `tools.yaml`.

Add this section to your `tools.yaml` (already included):

```yaml
# Antigravity picks up this config automatically
# No additional setup needed — just run: python c:\mcp\server.py
```

Or in Antigravity's MCP settings, point to `python c:\mcp\server.py`.

---

## 🧪 Step 7 — Test Example Queries

Once connected via any client, try these natural language questions:

| Question | What it does |
|----------|-------------|
| `What tables do I have?` | Lists all tables via `get_schema` |
| `What is total sales this year?` | `SUM(amount)` filtered by year |
| `Show top 5 customers by revenue` | `ORDER BY` + `LIMIT 5` |
| `Give monthly growth trend for last 6 months` | `GROUP BY MONTH()` aggregation |
| `Which product has the highest profit margin?` | Ratio calculation + `ORDER BY` |
| `How many orders were placed last week?` | `COUNT` + date filter |

---

## 🛠️ Available MCP Tools

| Tool | Description |
|------|-------------|
| `run_query(prompt)` | NL → SQL → execute → results |
| `get_schema()` | Show all tables and columns |
| `explain_query(prompt)` | Preview SQL + plain English explanation |
| `get_history(limit)` | See recent queries |
| `refresh_schema()` | Re-read schema after DB changes |

---

## 🔒 Safety Rules

By default, only `SELECT / SHOW / DESCRIBE / EXPLAIN` queries are allowed.

To enable write operations, edit `tools.yaml`:
```yaml
safety:
  allow_select_only: true
  allowed_write_operations: ["UPDATE"]  # Add ops you want to enable
```

`DROP`, `TRUNCATE`, `GRANT`, `REVOKE`, `ALTER` are **permanently blocked**.

---

## 🧩 Troubleshooting

| Problem | Solution |
|---------|----------|
| `Cannot connect to database` | Check host/port/credentials in `tools.yaml` |
| `Access denied` | Verify MySQL user has SELECT privileges |
| `API key error` | Set `ai_provider.api_key` or `AI_API_KEY` env var |
| `Table not found` | Run `refresh_schema()` tool after DB changes |
| `Module not found` | Run `pip install -r requirements.txt` |
| Claude Desktop not connecting | Check path in `claude_desktop_config.json`, restart Claude |

---

## 📁 Project Structure

```
c:\mcp\
├── server.py           # MCP server (main entry point)
├── db.py               # MySQL connection pool
├── schema_reader.py    # Auto schema discovery
├── nlp_to_sql.py       # Natural language → SQL (OpenAI/Claude/Ollama)
├── query_executor.py   # Safe SQL execution pipeline
├── safety.py           # SQL validation & blocklist
├── config_loader.py    # tools.yaml loader + env var fallback
├── query_history.py    # Query history + result caching
├── tools.yaml          # ← Edit this with your credentials
├── requirements.txt    # Python dependencies
└── README_SETUP.md     # This file
```
