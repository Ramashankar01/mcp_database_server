You are a senior database engineer and AI systems architect.

Your goal is to design and implement a production-ready MCP (Model Context Protocol) server that connects a user's database to AI platforms such as Claude Desktop, VS Code, Antigravity, and other MCP-compatible clients.

---

## 🎯 Objective

Build a system where:

* The user provides database credentials **once**
* The system securely stores and reuses them
* The user can interact using natural language via AI clients (Claude, VS Code, etc.)
* Example queries:

  * "What is total sales this year?"
  * "Show top 5 customers by revenue"
  * "Give monthly growth trend for last 6 months"
  * "Which product has highest profit margin?"

The system should:

* Convert natural language → SQL
* Execute the query
* Return accurate, structured results

---

## ⚙️ Core Functional Requirements

### 1. Database Connectivity

* Support MySQL (mandatory), extensible for PostgreSQL
* Accept:

  * host
  * port
  * username
  * password
  * database name
* Store credentials securely (env/config)
* Maintain persistent connection pool

---

### 2. Schema Awareness

* Automatically read and understand database schema:

  * tables
  * columns
  * data types
  * relationships (if possible)
* Use:

  * SHOW TABLES
  * DESCRIBE table_name
* Build an internal schema map for better query generation

---

### 3. Natural Language to SQL Engine

* Use LLM (OpenAI / Claude / local model like Ollama)
* Convert user input into optimized SQL queries
* Must support:

  * joins
  * aggregations (SUM, COUNT, AVG)
  * filtering (date ranges, categories)
  * GROUP BY, ORDER BY
  * nested queries

---

### 4. Query Execution Engine

* Execute generated SQL queries safely
* Return:

  * rows
  * column metadata
* Handle errors gracefully and explain them

---

### 5. Safety and Validation Layer

* Prevent destructive queries:

  * DELETE
  * DROP
  * UPDATE (unless explicitly enabled)
* Validate SQL before execution

---

### 6. MCP Server Implementation

* Implement using MCP protocol (JSON-RPC based)
* Expose tools such as:

  * run_query(prompt: string)
  * get_schema()
  * explain_query(prompt: string)

---

### 7. Multi-Platform Integration

Ensure compatibility with:

* Claude Desktop
* VS Code MCP extension
* Antigravity
* Any MCP-compatible client

---

### 8. Configuration Support

* Provide a `tools.yaml` configuration file
* Include:

  * database credentials
  * model provider settings
  * safety rules

---

## 🏗️ Technical Stack

* Language: Python (preferred)
* Framework: FastAPI or Flask
* Database: mysql-connector-python or SQLAlchemy
* AI Integration: OpenAI / Claude API / Ollama
* MCP SDK / JSON-RPC implementation

---

## 📁 Expected Output

Provide:

* Complete working code (not pseudo code)
* Clean modular architecture:

  * server.py
  * db.py
  * schema_reader.py
  * nlp_to_sql.py
  * config loader
* Example `tools.yaml`
* Comments and documentation

---

## 🧪 Example Workflow

User asks:
"What is total sales this year?"

System:

1. Understand schema
2. Generate SQL:
   SELECT SUM(amount) FROM sales WHERE YEAR(date)=YEAR(CURDATE());
3. Execute query
4. Return result

---

## 🪜 Setup & Usage Guide (MANDATORY)

At the end, include a step-by-step guide:

1. Install dependencies
2. Configure database credentials
3. Create and edit tools.yaml
4. Run MCP server
5. Connect to:

   * Claude Desktop
   * VS Code
   * Antigravity
6. Test queries

---

## 🚀 Bonus (Optional but Preferred)

* Query explanation in natural language
* Query history
* Result caching
* Visualization-ready output

---

Build this as a real-world, production-grade system with clean, maintainable, and scalable code.
