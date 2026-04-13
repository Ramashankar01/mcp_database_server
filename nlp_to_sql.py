"""
nlp_to_sql.py
-------------
Converts natural language questions to SQL using the configured LLM provider.
Supports: OpenAI, Anthropic (Claude), Ollama (local).
"""

import re
from typing import Optional

from config_loader import get_config
from schema_reader import get_schema_as_text

# ── System prompt template ────────────────────────────────────────────────────

SYSTEM_PROMPT_TEMPLATE = """You are an expert MySQL database analyst.

Your task is to convert the user's natural language question into a valid, optimized MySQL SELECT query.

DATABASE SCHEMA:
{schema}

RULES:
1. Output ONLY the raw SQL query. No explanation, no markdown fences, no commentary.
2. Always write valid MySQL syntax.
3. Use table and column names exactly as shown in the schema.
4. Prefer JOINs over subqueries when possible.
5. Use aggregations (SUM, COUNT, AVG, MAX, MIN) when appropriate.
6. Always add a LIMIT clause (default: LIMIT 100) unless the user asks for all records.
7. Use DATE/DATETIME functions for date-related queries (YEAR(), MONTH(), DATE_FORMAT(), etc.).
8. Never generate DROP, DELETE, UPDATE, INSERT, ALTER, or TRUNCATE statements.
9. If the question cannot be answered with the given schema, output exactly: CANNOT_ANSWER
"""


def _build_system_prompt() -> str:
    schema_text = get_schema_as_text()
    return SYSTEM_PROMPT_TEMPLATE.format(schema=schema_text)


def _extract_sql(raw: str) -> str:
    """Strip markdown code fences and whitespace from LLM output."""
    # Remove ```sql ... ``` or ``` ... ```
    raw = re.sub(r"```(?:sql)?\s*", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"```", "", raw)
    return raw.strip()


# ── Provider implementations ──────────────────────────────────────────────────

def _call_openai(user_message: str, system_prompt: str) -> str:
    from openai import OpenAI
    cfg = get_config().ai_provider
    client = OpenAI(api_key=cfg.api_key)
    response = client.chat.completions.create(
        model=cfg.model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        temperature=0,
        max_tokens=512,
    )
    return response.choices[0].message.content or ""


def _call_anthropic(user_message: str, system_prompt: str) -> str:
    import anthropic
    cfg = get_config().ai_provider
    client = anthropic.Anthropic(api_key=cfg.api_key)
    response = client.messages.create(
        model=cfg.model,
        max_tokens=512,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
        temperature=0,
    )
    return response.content[0].text if response.content else ""


def _call_ollama(user_message: str, system_prompt: str) -> str:
    import ollama
    cfg = get_config().ai_provider
    client = ollama.Client(host=cfg.ollama_base_url)
    response = client.chat(
        model=cfg.model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        options={"temperature": 0},
    )
    return response["message"]["content"] or ""


# ── Public API ────────────────────────────────────────────────────────────────

class CannotAnswerError(Exception):
    """Raised when the LLM cannot answer the question with the current schema."""
    pass


def natural_language_to_sql(question: str) -> str:
    """
    Convert a natural language question to a SQL query.
    Raises CannotAnswerError if the question cannot be mapped to the schema.
    Raises RuntimeError on provider/network errors.
    """
    cfg = get_config()
    system_prompt = _build_system_prompt()

    provider = cfg.ai_provider.provider

    # First attempt
    raw = _invoke_provider(provider, question, system_prompt)
    sql = _extract_sql(raw)

    # Retry once if output is clearly malformed
    if not sql or len(sql) < 6:
        raw = _invoke_provider(provider, question, system_prompt)
        sql = _extract_sql(raw)

    if sql.upper().startswith("CANNOT_ANSWER"):
        raise CannotAnswerError(
            "I could not generate a SQL query for that question based on the current schema. "
            "Please rephrase or check that the relevant tables/columns exist."
        )

    return sql


def explain_natural_language_query(question: str) -> dict:
    """
    Generate SQL for the question AND provide a plain-English explanation.
    Returns {"sql": "...", "explanation": "..."}
    """
    sql = natural_language_to_sql(question)

    explain_prompt = (
        f"The following SQL query was generated to answer the question: '{question}'\n\n"
        f"SQL:\n{sql}\n\n"
        "Please explain in 2-4 sentences what this query does in plain English, "
        "suitable for a non-technical user. Be concise."
    )

    cfg = get_config()
    provider = cfg.ai_provider.provider
    explanation = _invoke_provider(provider, explain_prompt, "You are a helpful data analyst.")

    return {"sql": sql, "explanation": explanation.strip()}


def _invoke_provider(provider: str, user_message: str, system_prompt: str) -> str:
    """Dispatch to the correct LLM provider."""
    if provider == "openai":
        return _call_openai(user_message, system_prompt)
    elif provider == "anthropic":
        return _call_anthropic(user_message, system_prompt)
    elif provider == "ollama":
        return _call_ollama(user_message, system_prompt)
    else:
        raise ValueError(
            f"Unknown AI provider '{provider}'. "
            "Valid options: openai | anthropic | ollama"
        )
