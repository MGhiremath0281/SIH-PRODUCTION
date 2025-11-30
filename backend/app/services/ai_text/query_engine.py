# app/services/query_engine.py
"""
Production-grade AI -> SQL query engine (thread-safe).
Responsibilities:
- Schema introspection
- Build safe prompts for Gemini
- Call Gemini safely (threaded, retry/backoff)
- Insert case_id/ufdr_id filters only where applicable
- Block destructive SQL
- Execute SQL in worker thread with timeout
- Serialize results (with row limit)
"""

from typing import Optional, Dict, Any, List, Tuple
import logging
import re
import time
import json
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from functools import partial

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.engine import Engine, Result

# LLM client - keep using google.generativeai as before
import google.generativeai as genai

# Config from your project
from app.core.config import settings

# ------------------------
# Configuration
# ------------------------
DATABASE_URL = settings.DATABASE_URL
GOOGLE_API_KEY = settings.GOOGLE_API_KEY
GEMINI_MODEL = "models/gemini-2.5-flash"

# Timeouts (seconds)
LLM_TIMEOUT = 10         # how long we'll wait for Gemini generation
PIPELINE_TIMEOUT = 20    # total allowed time for full pipeline per request
SQL_EXEC_TIMEOUT = 8     # how long to wait for SQL execution
MAX_ROWS_RETURN = 2000   # hard-cap on rows serialized (prevent OOM)

# Thread pool for blocking work (LLM + SQL)
executor = ThreadPoolExecutor(max_workers=6)

# Configure Gemini
genai.configure(api_key=GOOGLE_API_KEY)

logger = logging.getLogger("query_engine")
logger.setLevel(logging.INFO)


# ------------------------
# Helper: schema introspection
# ------------------------
def load_schema(engine: Engine) -> Tuple[str, pd.DataFrame]:
    sql = """
    SELECT table_name, column_name, data_type
    FROM information_schema.columns
    WHERE table_schema = 'public'
    ORDER BY table_name, ordinal_position;
    """
    df = pd.read_sql(sql, engine)

    schema_text_lines: List[str] = []
    for table in df["table_name"].unique():
        cols = df[df["table_name"] == table]["column_name"].tolist()
        schema_text_lines.append(f"- {table}({', '.join(cols)})")

    schema_text = "\n".join(schema_text_lines)
    return schema_text, df


def get_tables_with_column(schema_df: pd.DataFrame, column_name: str) -> List[str]:
    return schema_df[schema_df["column_name"] == column_name]["table_name"].unique().tolist()


# ------------------------
# Prompt builder & LLM call
# ------------------------
def build_prompt(
    schema_text: str,
    tables_case: List[str],
    tables_ufdr: List[str],
    case_id: str,
    ufdr_id: Optional[str],
) -> str:
    tables_case_str = ", ".join(tables_case) if tables_case else "None"
    tables_ufdr_str = ", ".join(tables_ufdr) if tables_ufdr else "None"

    # ---------------------------
    # IMPORTANT FIX:
    # Only enforce ufdr_id if provided
    # ---------------------------
    ufdr_filter_rule = (
        f"- Tables with ufdr_id: {tables_ufdr_str}\n"
        f"  Restrict results to ufdr_id = '{ufdr_id}'.\n"
        if ufdr_id not in [None, "", "None", "null"]
        else
        f"- Tables with ufdr_id: {tables_ufdr_str}\n"
        f"  Do NOT add ufdr_id filter unless user explicitly mentions UFDR.\n"
    )

    prompt = f"""
You are a PostgreSQL SQL generator. Output ONLY valid SQL (no markdown, no explanation, no comments).

Database schema:
{schema_text}

FILTER RULES:
- Tables with case_id: {tables_case_str}
  Always restrict results to case_id = '{case_id}'.

{ufdr_filter_rule}

Rules:
- If WHERE exists → append filters using AND.
- If no WHERE → create WHERE with filters.
- Only add filters to tables that actually have those columns.
- Do NOT generate DROP/DELETE/TRUNCATE/ALTER/UPDATE/INSERT/CREATE.
- Do NOT hallucinate table/column names.
- Output only pure SQL terminated with a single semicolon (;).
"""
    return prompt



def ask_gemini_raw(question: str, prompt: str) -> str:
    """
    Synchronous Gemini call. Keep this minimal and clean.
    We will run this in a ThreadPoolExecutor to avoid blocking.
    """
    model = genai.GenerativeModel(GEMINI_MODEL)

    # Use a simple generate_content call. If you need streaming, adjust accordingly.
    resp = model.generate_content([prompt, question])
    sql = getattr(resp, "text", "") or ""
    # Clean code blocks/artifacts
    sql = sql.replace("```sql", "").replace("```", "").replace("`", "").strip()
    return sql


def ask_gemini(question: str, prompt: str, timeout: int = LLM_TIMEOUT) -> str:
    """
    Run Gemini in executor with a timeout and minimal retry/backoff.
    """
    # simple retry policy
    attempts = 2
    delay = 0.8
    for attempt in range(attempts):
        future = executor.submit(ask_gemini_raw, question, prompt)
        try:
            sql = future.result(timeout=timeout)
            return sql
        except FutureTimeoutError:
            future.cancel()
            logger.warning("Gemini timed out on attempt %d", attempt + 1)
        except Exception as e:
            logger.exception("Gemini call failed: %s (attempt %d)", e, attempt + 1)

        time.sleep(delay * (attempt + 1))

    raise RuntimeError("Gemini generation failed after retries")


# ------------------------
# SQL safety
# ------------------------
def is_sql_safe(sql: str) -> bool:
    forbidden = [
        r"\bdelete\b",
        r"\bdrop\b",
        r"\btruncate\b",
        r"\balter\b",
        r"\bupdate\b",
        r"\binsert\b",
        r"\bcreate\b",
    ]
    check = sql.lower()
    return not any(re.search(pat, check) for pat in forbidden)


# ------------------------
# Filter insertion helpers
# ------------------------
_order_pattern = re.compile(r"(?i)\b(order\s+by|group\s+by|limit)\b")

def insert_condition(sql: str, condition: str) -> str:
    sql = sql.strip()
    if re.search(r"(?i)\bwhere\b", sql):
        # insert 'AND condition' before ORDER/GROUP/LIMIT if present
        return _order_pattern.sub(lambda m: f" AND {condition} {m.group(1)}", sql, count=1)
    else:
        # insert WHERE before ORDER/GROUP/LIMIT or at end
        return _order_pattern.sub(lambda m: f" WHERE {condition} {m.group(1)}", sql, count=1)


def apply_filters(
    sql: str,
    case_id: str,
    ufdr_id: Optional[str],
    tables_case: List[str],
    tables_ufdr: List[str],
) -> str:
    sql = sql.strip().rstrip(";")
    sql_lower = sql.lower()

    # Apply case_id filters
    for table in tables_case:
        if f"from {table}" in sql_lower or f"join {table}" in sql_lower:
            condition = f"{table}.case_id = {int(case_id)}"
            sql = insert_condition(sql, condition)
            sql_lower = sql.lower()

    # Apply ufdr_id ONLY if it exists AND is numeric
    if ufdr_id not in [None, "", "None", "null"]:
        try:
            ufdr_numeric = int(ufdr_id)
        except:
            ufdr_numeric = None

        if ufdr_numeric is not None:
            for table in tables_ufdr:
                if f"from {table}" in sql_lower or f"join {table}" in sql_lower:
                    condition = f"{table}.ufdr_id = {ufdr_numeric}"
                    sql = insert_condition(sql, condition)
                    sql_lower = sql.lower()

    return sql + ";"


# ------------------------
# SQL execution (threaded)
# ------------------------
engine = create_engine(DATABASE_URL, future=True)

def _execute_sql_blocking(sql: str, row_limit: int = MAX_ROWS_RETURN) -> Dict[str, Any]:
    """
    Blocking SQL execution function run in a worker thread.
    Handles JSONB lists/dicts safely.
    """
    if not isinstance(sql, str):
        raise TypeError("SQL must be a raw string, not a TextClause")

    try:
        with engine.connect() as conn:
            result: Result = conn.execute(text(sql))
            cols = list(result.keys())

            rows = result.fetchmany(row_limit + 1)
            truncated = len(rows) > row_limit
            if truncated:
                rows = rows[:row_limit]

            output = []

            for row in rows:
                row_dict = {}

                for col, val in zip(cols, row):

                    # ---- FIX: HANDLE LIST / DICT FIRST ----
                    if isinstance(val, (list, dict)):
                        row_dict[col] = val
                        continue

                    # ---- BYTE TYPES ----
                    if isinstance(val, (bytes, bytearray)):
                        row_dict[col] = val.decode(errors="ignore")
                        continue

                    # ---- NULL / NaN CHECK ----
                    if val is None:
                        row_dict[col] = None
                        continue

                    # Avoid Pandas isna() on lists or objects
                    try:
                        if pd.isna(val):
                            row_dict[col] = None
                            continue
                    except Exception:
                        # pd.isna(val) fails for arrays → fallback
                        row_dict[col] = val
                        continue

                    # ---- BASIC TYPES ----
                    if isinstance(val, (int, float, bool, str)):
                        row_dict[col] = val
                        continue

                    # ---- FALLBACK ----
                    row_dict[col] = str(val)

                output.append(row_dict)

            return {
                "columns": cols,
                "rows": output,
                "truncated": truncated,
            }

    except SQLAlchemyError:
        logger.exception("SQL execution error for SQL: %s", sql)
        raise


def run_sql_and_serialize(sql: str, timeout: int = SQL_EXEC_TIMEOUT) -> Dict[str, Any]:
    future = executor.submit(_execute_sql_blocking, sql, MAX_ROWS_RETURN)
    try:
        return future.result(timeout=timeout)
    except FutureTimeoutError:
        future.cancel()
        logger.warning("SQL execution timed out")
        raise RuntimeError("SQL execution timed out")
    except Exception as e:
        logger.exception("SQL execution error: %s", e)
        raise


# ------------------------
# Main pipeline
# ------------------------
def generate_and_run(question: str, case_id: str, ufdr_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Full synchronous pipeline. Intentionally blocking — caller should run this
    in a worker thread (we will do that from the FastAPI route).
    """

    # 1. Schema
    schema_text, schema_df = load_schema(engine)
    tables_case = get_tables_with_column(schema_df, "case_id")
    tables_ufdr = get_tables_with_column(schema_df, "ufdr_id")

    # 2. Prompt + LLM
    prompt = build_prompt(schema_text, tables_case, tables_ufdr, case_id, ufdr_id)
    sql_raw = ask_gemini(question, prompt, timeout=LLM_TIMEOUT)

    # 3. Filter insertion & safety
    sql_final = apply_filters(sql_raw, case_id, ufdr_id, tables_case, tables_ufdr)

    if not is_sql_safe(sql_final):
        logger.warning("Blocked unsafe SQL: %s", sql_final)
        raise ValueError("Unsafe SQL detected (destructive statements blocked)")

    # 4. Execute & serialize (threaded with timeout)
    result = run_sql_and_serialize(sql_final, timeout=SQL_EXEC_TIMEOUT)

    return {
        "sql_raw": sql_raw,
        "sql_final": sql_final,
        "result": {
            "columns": result["columns"],
            "rows": result["rows"],
            "truncated": result.get("truncated", False),
        },
    }


# ------------------------
# Utility: get ufdr files for a case (fast)
# ------------------------
def get_ufdr_files_for_case(case_id: str) -> List[Dict[str, Any]]:
    sql = """
    SELECT id, case_id, filename
    FROM ufdr_files
    WHERE case_id = :case_id
    ORDER BY id;
    """
    with engine.connect() as conn:
        r = conn.execute(text(sql), {"case_id": case_id})
        rows = r.fetchall()

    out = []
    for row in rows:
        out.append({"id": row[0], "case_id": row[1], "filename": row[2]})
    return out


# ------------------------
# Recommended DB index helper (run in pgAdmin)
# ------------------------
def recommended_indexes_sql() -> List[str]:
    return [
        "CREATE INDEX IF NOT EXISTS idx_call_logs_case ON call_logs(case_id);",
        "CREATE INDEX IF NOT EXISTS idx_call_logs_ufdr ON call_logs(ufdr_id);",
        "CREATE INDEX IF NOT EXISTS idx_messages_case ON messages(case_id);",
        "CREATE INDEX IF NOT EXISTS idx_messages_ufdr ON messages(ufdr_id);",
    ]
