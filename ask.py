"""
ask.py – natural-language data chat over the Zippto DuckDB.

Usage:
    python ask.py "How many night orders are there since launch?"

API key:  set LLM_API_KEY (env var) or put it in .streamlit/secrets.toml:
    LLM_API_KEY = "gsk_..."
    LLM_MODEL   = "qwen/qwen3.8-27b"      # optional, this is the default

Endpoint: https://api.groq.com/openai/v1/chat/completions  (OpenAI-compatible)
"""
from __future__ import annotations

import os
import re
import sys
import time
from pathlib import Path

import duckdb
import requests

# ── 1. Config ──────────────────────────────────────────────────────────────────

ROOT = Path(__file__).resolve().parent

def _load_secrets() -> dict:
    """Read .streamlit/secrets.toml without importing streamlit."""
    path = ROOT / ".streamlit" / "secrets.toml"
    if not path.exists():
        return {}
    try:
        import tomllib          # Python 3.11+
    except ImportError:
        try:
            import tomli as tomllib  # pip install tomli
        except ImportError:
            return {}
    return tomllib.loads(path.read_text(encoding="utf-8"))

_secrets = _load_secrets()

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
API_KEY  = os.environ.get("LLM_API_KEY") or _secrets.get("LLM_API_KEY", "")
MODEL    = os.environ.get("LLM_MODEL")   or _secrets.get("LLM_MODEL", "qwen/qwen3.8-27b")

# ── 2. Schema snapshot ─────────────────────────────────────────────────────────

_SCHEMA = """
Tables in data/zippto.duckdb (all timestamps already in IST):

orders_clean:
  order_id TEXT, customer_id TEXT, store_id TEXT, rider_id TEXT, city TEXT,
  created_at_ist TIMESTAMP, hour_ist INT, is_night BOOL (TRUE when hour_ist < 4, i.e. 00:00-03:59 IST),
  since_launch BOOL (TRUE when created_at_ist >= 2026-09-28 00:00 IST), gmv DOUBLE,
  discount DOUBLE, delivery_fee DOUBLE, refund_amount DOUBLE,
  promised_minutes INT, delivered_minutes DOUBLE, on_time BOOL, promo_code TEXT

order_margin (view — same rows as orders_clean plus):
  margin_before_store DOUBLE  -- net revenue minus rider and packaging cost
  (Do NOT use CREATE VIEW or CREATE TABLE; this view already exists.)

night_store_cost:
  city TEXT, store_id TEXT, night DATE, store_cost DOUBLE

experiment:
  customer_id TEXT, experiment_group TEXT  -- values: 'free_delivery' or 'control'

stores:
  store_id TEXT, city TEXT, night_enabled BOOL

customers:
  customer_id TEXT, city TEXT, signup_date DATE

rider_cost:
  hour INT, rider_cost_per_order DOUBLE

cost_sheet (single row):
  gross_margin_on_goods DOUBLE, packaging_cost_per_order DOUBLE,
  night_store_cost_per_store_per_night_inr DOUBLE

Key definitions:
- Night order  = is_night IS TRUE  (hour_ist < 4)
- Since launch = since_launch IS TRUE  (from 28 Sep 2026)
- Contribution margin per NIGHT order:
    (sum(margin_before_store) - (SELECT sum(store_cost) FROM night_store_cost)) / count(*)
    WHERE since_launch AND is_night
- Contribution margin per DAY order:
    sum(margin_before_store) / count(*)
    WHERE since_launch AND NOT is_night
    (store_cost is zero for day orders)
"""

_SYSTEM = (
    "/no_think\n\n"
    "You are a SQL analyst for Zippto, a quick-commerce platform. "
    "Answer questions by writing a single DuckDB SQL query in ```sql ... ``` fences, "
    "then stating the numeric answer in one or two plain-English sentences.\n\n"
    "IMPORTANT:\n"
    "- Use only SELECT statements. NEVER use CREATE, INSERT, UPDATE, DROP, or any DDL.\n"
    "- The order_margin view already exists; do not recreate it.\n"
    "- Quote city names exactly: Bengaluru, Mumbai, Gurugram, Hyderabad.\n"
    "- For 'night orders per user' metrics, the denominator is ALL assigned users in the\n"
    "  experiment table (including those with zero night orders), not just those who ordered.\n"
    "  Use: count(o.order_id) / count(DISTINCT e.customer_id) with a LEFT JOIN.\n\n"
    f"Schema:\n{_SCHEMA}"
)

# ── 3. LLM call with retry on 429 ─────────────────────────────────────────────

def _chat(messages: list[dict], max_retries: int = 5) -> str:
    if not API_KEY:
        raise RuntimeError(
            "No API key found. Set LLM_API_KEY in environment or .streamlit/secrets.toml."
        )
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
    payload = {"model": MODEL, "messages": messages, "temperature": 0, "max_tokens": 4096}
    for attempt in range(max_retries):
        resp = requests.post(GROQ_URL, headers=headers, json=payload, timeout=60)
        if resp.status_code == 429:
            wait = int(resp.headers.get("Retry-After", 2 ** attempt))
            time.sleep(wait)
            continue
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
    raise RuntimeError(f"Rate-limited after {max_retries} retries.")

# ── 4. SQL extraction and execution ───────────────────────────────────────────

def _extract_sql(text: str) -> str | None:
    m = re.search(r"```sql\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    return m.group(1).strip() if m else None


def _run_sql(sql: str) -> str:
    """Run sql against zippto.duckdb in a fresh in-memory connection (safe for read-only DB)."""
    db = ROOT / "data" / "zippto.duckdb"
    if not db.exists():
        import run_pipeline
        run_pipeline.main()

    # Open an in-memory connection and attach the file DB read-only
    con = duckdb.connect(":memory:")
    con.execute(f"ATTACH '{db}' AS zippto (READ_ONLY)")

    # Expose all tables/views from the file DB into the default schema
    tables = con.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_catalog = 'zippto'"
    ).fetchall()
    for (tbl,) in tables:
        con.execute(f"CREATE VIEW {tbl} AS SELECT * FROM zippto.{tbl}")

    # Create only the order_margin view (the SELECT-based view from 04_margin.sql).
    # Skip CREATE TABLE night_store_cost — it already exists via the attachment above.
    con.execute("""
        CREATE OR REPLACE VIEW order_margin AS
        SELECT o.*, c.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee
               - r.rider_cost_per_order - c.packaging_cost_per_order AS margin_before_store
        FROM orders_clean o
        JOIN rider_cost r ON r.hour = o.hour_ist
        CROSS JOIN cost_sheet c
    """)

    statements = duckdb.extract_statements(sql)
    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        raise ValueError("Only a single SELECT is allowed.")
    con.execute("SET enable_external_access=false")
    con.execute("SET lock_configuration=true")
    rel  = con.execute(sql)
    cols = rel.description
    rows = rel.fetchmany(50)
    con.close()

    header = " | ".join(c[0] for c in cols)
    sep    = " | ".join("---" for _ in cols)
    lines  = [header, sep] + [" | ".join(str(v) for v in r) for r in rows]
    return "\n".join(lines)

# ── 5. Main ask() function ────────────────────────────────────────────────────

def ask(question: str, verbose: bool = False) -> str:
    """Ask a natural-language question; return the LLM's plain-English answer."""
    messages = [
        {"role": "system", "content": _SYSTEM},
        {"role": "user",   "content": question},
    ]
    reply = _chat(messages)
    if verbose:
        print("── LLM reply ──\n", reply)

    sql = _extract_sql(reply)
    if sql is None:
        return reply   # LLM answered without needing a query

    try:
        result_table = _run_sql(sql)
    except Exception as exc:
        # Feed the error back for one self-correction attempt
        messages += [
            {"role": "assistant", "content": reply},
            {"role": "user",      "content": f"That SQL raised an error:\n{exc}\nPlease fix it."},
        ]
        reply = _chat(messages)
        sql2 = _extract_sql(reply)
        if sql2:
            try:
                result_table = _run_sql(sql2)
            except Exception as exc2:
                raise RuntimeError(f"SQL failed after correction: {exc2}") from exc2
        else:
            return reply

    # Second LLM pass: give it the result to phrase the final answer
    messages += [
        {"role": "assistant", "content": reply},
        {"role": "user",      "content": f"Query result:\n{result_table}\n\nNow give the plain-English answer."},
    ]
    return _chat(messages)


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "How many night orders are there since launch?"
    print(ask(q, verbose=True))
