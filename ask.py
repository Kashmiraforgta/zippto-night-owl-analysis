"""
ask.py – natural-language data chat over the Zippto DuckDB.

Usage:
    python ask.py "How many night orders are there since launch?"

API key:  set LLM_API_KEY (env var) or put it in .streamlit/secrets.toml:
    [secrets]
    LLM_API_KEY = "gsk_..."
    LLM_MODEL   = "llama3-70b-8192"      # optional, this is the default

Endpoint: https://api.groq.com/openai/v1/chat/completions  (OpenAI-compatible)
"""
from __future__ import annotations

import json
import os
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
        import tomllib  # Python 3.11+
    except ImportError:
        try:
            import tomli as tomllib  # pip install tomli
        except ImportError:
            return {}
    return tomllib.loads(path.read_text(encoding="utf-8"))

_secrets = _load_secrets()

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
API_KEY  = os.environ.get("LLM_API_KEY")  or _secrets.get("LLM_API_KEY", "")
MODEL    = os.environ.get("LLM_MODEL")    or _secrets.get("LLM_MODEL", "llama3-70b-8192")

# ── 2. Schema snapshot ─────────────────────────────────────────────────────────

_SCHEMA = """
Tables in data/zippto.duckdb (all timestamps already in IST):

orders_clean:
  order_id TEXT, customer_id TEXT, store_id TEXT, rider_id TEXT, city TEXT,
  created_at_ist TIMESTAMP, hour_ist INT, is_night BOOL (00-04 IST),
  since_launch BOOL (>= 2026-09-28 00:00 IST), gmv DOUBLE, discount DOUBLE,
  delivery_fee DOUBLE, refund_amount DOUBLE, promised_minutes INT,
  delivered_minutes DOUBLE, on_time BOOL, promo_code TEXT

order_margin (view over orders_clean):
  all orders_clean columns plus:
  margin_before_store DOUBLE  -- net revenue minus rider and packaging cost

night_store_cost:
  city TEXT, store_id TEXT, night DATE, store_cost DOUBLE

experiment:
  customer_id TEXT, experiment_group TEXT ('free_delivery' or 'control')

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
- Night = hour_ist < 4 (i.e. 00:00–03:59 IST)
- Since launch = since_launch IS TRUE  (from 28 Sep 2026)
- Contribution margin per night order includes store cost:
    (sum(margin_before_store) - sum(store_cost from night_store_cost)) / count(*)
  For day orders store_cost is zero.
"""

_SYSTEM = f"""You are a SQL analyst for Zippto, a quick-commerce platform.
Answer the user's question by writing a single DuckDB SQL query, then running it,
then giving a plain-English answer with numbers.

Database schema:
{_SCHEMA}

Rules:
- Write exactly one SQL query per answer; wrap it in ```sql ... ``` fences.
- Never SELECT * on large tables; limit to relevant columns.
- Quote city names exactly: Bengaluru, Mumbai, Gurugram, Hyderabad.
- After the SQL block, state the numeric answer in one or two sentences.
"""

# ── 3. LLM call with retry on 429 ─────────────────────────────────────────────

def _chat(messages: list[dict], max_retries: int = 5) -> str:
    if not API_KEY:
        raise RuntimeError(
            "No API key found. Set LLM_API_KEY in environment or .streamlit/secrets.toml."
        )
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
    payload = {"model": MODEL, "messages": messages, "temperature": 0, "max_tokens": 1024}
    for attempt in range(max_retries):
        resp = requests.post(GROQ_URL, headers=headers, json=payload, timeout=30)
        if resp.status_code == 429:
            wait = int(resp.headers.get("Retry-After", 2 ** attempt))
            time.sleep(wait)
            continue
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
    raise RuntimeError(f"Rate-limited after {max_retries} retries.")

# ── 4. SQL extraction and execution ───────────────────────────────────────────

def _extract_sql(text: str) -> str | None:
    import re
    m = re.search(r"```sql\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    return m.group(1).strip() if m else None


def _run_sql(sql: str) -> str:
    db = ROOT / "data" / "zippto.duckdb"
    if not db.exists():
        import run_pipeline
        run_pipeline.main()
    with duckdb.connect(str(db), read_only=True) as con:
        # margin view is defined in 04_margin.sql; recreate read-only-safe
        con.execute((ROOT / "sql" / "04_margin.sql").read_text(encoding="utf-8"))
        rel = con.execute(sql)
        cols = rel.description
        rows = rel.fetchmany(50)
    header = " | ".join(c[0] for c in cols)
    sep    = " | ".join("---" for _ in cols)
    lines  = [header, sep] + [" | ".join(str(v) for v in r) for r in rows]
    return "\n".join(lines)

# ── 5. Main ask() function ────────────────────────────────────────────────────

def ask(question: str, verbose: bool = False) -> str:
    """Ask a natural-language question; return the LLM's plain-English answer."""
    messages = [
        {"role": "system",  "content": _SYSTEM},
        {"role": "user",    "content": question},
    ]
    reply = _chat(messages)
    if verbose:
        print("── LLM reply ──\n", reply)

    sql = _extract_sql(reply)
    if sql is None:
        return reply   # LLM answered without SQL (e.g. a definition question)

    try:
        result_table = _run_sql(sql)
    except Exception as exc:
        # Feed the error back for one correction attempt
        messages += [
            {"role": "assistant", "content": reply},
            {"role": "user",      "content": f"That SQL raised an error:\n{exc}\nPlease fix it."},
        ]
        reply = _chat(messages)
        sql2 = _extract_sql(reply)
        if sql2:
            result_table = _run_sql(sql2)
        else:
            return reply

    # Second pass: give the LLM the query result so it can phrase the answer
    messages += [
        {"role": "assistant", "content": reply},
        {"role": "user",      "content": f"Query result:\n{result_table}\n\nNow give the plain-English answer."},
    ]
    final = _chat(messages)
    return final


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "How many night orders are there since launch?"
    print(ask(q, verbose=True))
