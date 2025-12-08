# app/services/query_engine.py
"""
Production-grade AI → SQL query engine (thread-safe).

Responsibilities:
- Schema introspection
- Build safe prompts for Gemini
- Call Gemini safely (threaded, retry/backoff)
- Insert case_id and ufdr_id filters correctly
- Block destructive SQL
- Execute SQL safely with timeout
- Serialize results with row limit
"""

from typing import Optional, Dict, Any, List, Tuple
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.engine import Engine, Result

import google.generativeai as genai

from app.core.config import settings

# --------------------------------------------------------------------
# CONFIG
# --------------------------------------------------------------------

DATABASE_URL = settings.DATABASE_URL
GOOGLE_API_KEY = settings.GOOGLE_API_KEY
GEMINI_MODEL = "gemini-2.5-flash"

LLM_TIMEOUT = 10
PIPELINE_TIMEOUT = 20
SQL_EXEC_TIMEOUT = 8
MAX_ROWS_RETURN = 2000

executor = ThreadPoolExecutor(max_workers=6)

logger = logging.getLogger("query_engine")
logger.setLevel(logging.INFO)

engine: Engine
model: genai.GenerativeModel

# --------------------------------------------------------------------
# INITIALIZATION
# --------------------------------------------------------------------

if GOOGLE_API_KEY in ["YOUR_API_KEY", "YOUR_NEW_AND_VALID_GEMINI_API_KEY_HERE", ""]:
    raise ValueError("Invalid Google API Key. Update app/core/config.py")

try:
    genai.configure(api_key=GOOGLE_API_KEY)
    model = genai.GenerativeModel(GEMINI_MODEL)
    logger.info("Gemini model initialized.")
except Exception as e:
    logger.critical("Gemini initialization failed: %s", e)
    raise

try:
    if "user:password" in DATABASE_URL:
        raise ValueError("DATABASE_URL placeholder detected.")

    connect_args = {"options": f"-c statement_timeout={SQL_EXEC_TIMEOUT * 1000}"}

    engine = create_engine(
        DATABASE_URL,
        future=True,
        pool_pre_ping=True,
        connect_args=connect_args
    )

    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))

    logger.info("Database connected successfully.")

except Exception as e:
    logger.critical("Database initialization failed: %s", e)
    raise

# --------------------------------------------------------------------
# SCHEMA INTROSPECTION
# --------------------------------------------------------------------

def load_schema(engine: Engine) -> Tuple[str, pd.DataFrame]:
    sql = """
    SELECT table_name, column_name, data_type
    FROM information_schema.columns
    WHERE table_schema = 'public'
    ORDER BY table_name, ordinal_position;
    """

    with engine.connect() as conn:
        df = pd.read_sql(text(sql), conn)

    lines = []
    for t in df["table_name"].unique():
        cols = df[df["table_name"] == t]["column_name"].tolist()
        lines.append(f"- {t}({', '.join(cols)})")

    return "\n".join(lines), df


def get_tables_with_column(df: pd.DataFrame, column_name: str) -> List[str]:
    return df[df["column_name"] == column_name]["table_name"].unique().tolist()

# --------------------------------------------------------------------
# UFDR HELPERS
# --------------------------------------------------------------------

def get_ufdr_ids_for_case(case_id: str) -> List[int]:
    sql = "SELECT id FROM ufdr_files WHERE case_id = :case_id"

    try:
        with engine.connect() as conn:
            rows = conn.execute(text(sql), {"case_id": case_id}).fetchall()
        return [r[0] for r in rows]
    except Exception:
        logger.exception("Failed to fetch UFDR IDs")
        return []

# --------------------------------------------------------------------
# PROMPT BUILDING
# --------------------------------------------------------------------

def build_prompt(schema_text: str, tables_case: List[str], tables_ufdr: List[str],
                 case_id: str, ufdr_id: Optional[str]) -> str:

    tables_case_str = ", ".join(tables_case) if tables_case else "None"
    tables_ufdr_str = ", ".join(tables_ufdr) if tables_ufdr else "None"

    if ufdr_id:
        ufdr_rule = (
            f"- Tables with ufdr_id: {tables_ufdr_str}\n"
            f"  If user mentions a specific UFDR ({ufdr_id}), include ufdr_id = {ufdr_id}.\n"
            f"  Otherwise restrict to UFDRs belonging to case {case_id}."
        )
    else:
        ufdr_rule = (
            f"- Tables with ufdr_id: {tables_ufdr_str}\n"
            f"  Always restrict to UFDRs belonging to case {case_id}."
        )

    return f"""
You are a PostgreSQL SQL generator. Output ONLY SQL (no markdown, no comments).

Schema:
{schema_text}

FILTER RULES:
- Tables with case_id: {tables_case_str}
  Always apply: case_id = '{case_id}'.

{ufdr_rule}

Rules:
- If WHERE exists, append filters with AND.
- If no WHERE, create one.
- Only use existing table/column names.
- Block DROP/DELETE/TRUNCATE/ALTER/UPDATE/INSERT/CREATE.
- Output must end with a semicolon.
"""

# --------------------------------------------------------------------
# GEMINI CALL
# --------------------------------------------------------------------

def ask_gemini_raw(question: str, prompt: str) -> str:
    resp = model.generate_content([prompt, question])
    sql = (resp.text or "").strip()
    sql = sql.replace("```sql", "").replace("```", "").replace("`", "")
    return sql.strip()


def ask_gemini(question: str, prompt: str, timeout: int = LLM_TIMEOUT) -> str:
    attempts = 2
    for i in range(attempts):
        future = executor.submit(ask_gemini_raw, question, prompt)
        try:
            return future.result(timeout=timeout)
        except FutureTimeoutError:
            logger.warning("Gemini timed out (attempt %d)", i + 1)
            future.cancel()
        except Exception as e:
            logger.error("Gemini error: %s", e)
        time.sleep(0.5)
    raise RuntimeError("Gemini generation failed")

# --------------------------------------------------------------------
# SQL SAFETY
# --------------------------------------------------------------------

def is_sql_safe(sql: str) -> bool:
    bad = ["delete", "drop", "truncate", "alter", "update", "insert", "create"]
    s = sql.lower()
    return not any(b in s for b in bad)


def sanitize_input(val: Optional[str], is_id: bool = False) -> Optional[str]:
    if val is None:
        return None
    val = str(val).strip()
    if is_id and not re.match(r"^[a-zA-Z0-9_-]+$", val):
        raise ValueError("Invalid ID format")
    return val

# --------------------------------------------------------------------
# FILTER INSERTION
# --------------------------------------------------------------------

order_pattern = re.compile(r"(?i)(\s+ORDER\s+BY|\s+GROUP\s+BY|\s+LIMIT)\b")

def insert_condition(sql: str, cond: str) -> str:
    sql = sql.strip().rstrip(";")
    m = order_pattern.search(sql)

    if m:
        idx = m.start()
        prefix = sql[:idx].rstrip()
        suffix = sql[idx:]
    else:
        prefix = sql
        suffix = ""

    if re.search(r"(?i)\bwhere\b", prefix):
        prefix += f" AND {cond}"
    else:
        prefix += f" WHERE {cond}"

    return prefix + suffix + ";"


def apply_filters(sql: str, case_id: str, ufdr_id: Optional[str],
                  tables_case: List[str], tables_ufdr: List[str],
                  allowed_ufdr_ids: List[int]) -> str:

    sql_clean = sql.strip().rstrip(";")
    sql_lower = sql_clean.lower()

    # CASE FILTER
    for t in tables_case:
        if f"from {t}" in sql_lower or f"join {t}" in sql_lower:
            sql_clean = insert_condition(sql_clean, f"{t}.case_id = '{case_id}'")
            sql_lower = sql_clean.lower()

    # UFDR SECURITY FILTER
    if allowed_ufdr_ids:
        allowed_str = ",".join(str(x) for x in allowed_ufdr_ids)
        for t in tables_ufdr:
            if f"from {t}" in sql_lower or f"join {t}" in sql_lower:
                sql_clean = insert_condition(sql_clean, f"{t}.ufdr_id IN ({allowed_str})")
                sql_lower = sql_clean.lower()

    # USER-REQUESTED UFDR FILTER
    if ufdr_id:
        try:
            ufid = int(ufdr_id)
            if ufid in allowed_ufdr_ids:
                for t in tables_ufdr:
                    if f"from {t}" in sql_lower or f"join {t}" in sql_lower:
                        sql_clean = insert_condition(sql_clean, f"{t}.ufdr_id = {ufid}")
                        sql_lower = sql_clean.lower()
        except ValueError:
            pass

    return sql_clean + ";"

# --------------------------------------------------------------------
# SQL EXECUTION
# --------------------------------------------------------------------

def _execute_sql_blocking(sql: str, limit: int) -> Dict[str, Any]:
    with engine.connect() as conn:
        result: Result = conn.execute(text(sql))

        if not result.returns_rows:
            return {"columns": ["message"], "rows": [f"Rows affected: {result.rowcount}"]}

        cols = list(result.keys())
        rows = result.fetchmany(limit + 1)
        truncated = len(rows) > limit
        rows = rows[:limit]

        output = []
        for r in rows:
            row = []
            for v in r:
                if isinstance(v, (list, dict)):
                    row.append(v)
                elif isinstance(v, (bytes, bytearray)):
                    row.append(v.decode(errors="ignore"))
                elif v is None:
                    row.append(None)
                else:
                    try:
                        if pd.isna(v):
                            row.append(None)
                            continue
                    except Exception:
                        pass
                    row.append(v)
            output.append(dict(zip(cols, row)))

        return {"columns": cols, "rows": output, "truncated": truncated}


def run_sql_and_serialize(sql: str, timeout: int = SQL_EXEC_TIMEOUT) -> Dict[str, Any]:
    future = executor.submit(_execute_sql_blocking, sql, MAX_ROWS_RETURN)
    try:
        return future.result(timeout=timeout)
    except FutureTimeoutError:
        future.cancel()
        raise RuntimeError("SQL execution timed out")

# --------------------------------------------------------------------
# MAIN PIPELINE
# --------------------------------------------------------------------

def generate_and_run(question: str, case_id: str, ufdr_id: Optional[str] = None):
    case_id = sanitize_input(case_id, is_id=True)
    ufdr_id = sanitize_input(ufdr_id, is_id=True) if ufdr_id else None

    schema_text, schema_df = load_schema(engine)
    tables_case = get_tables_with_column(schema_df, "case_id")
    tables_ufdr = get_tables_with_column(schema_df, "ufdr_id")

    allowed = get_ufdr_ids_for_case(case_id)

    prompt = build_prompt(schema_text, tables_case, tables_ufdr, case_id, ufdr_id)
    sql_raw = ask_gemini(question, prompt)

    sql_final = apply_filters(sql_raw, case_id, ufdr_id, tables_case, tables_ufdr, allowed)

    if not is_sql_safe(sql_final):
        raise ValueError("Unsafe SQL blocked.")

    result = run_sql_and_serialize(sql_final)

    return {
        "sql_raw": sql_raw,
        "sql_final": sql_final,
        "result": result,
    }

# --------------------------------------------------------------------
# UFDR FILES UTILITY
# --------------------------------------------------------------------

def get_ufdr_files_for_case(case_id: str) -> List[Dict[str, Any]]:
    case_id = sanitize_input(case_id, is_id=True)
    sql = """
    SELECT id, case_id, filename
    FROM ufdr_files
    WHERE case_id = :case_id
    ORDER BY id
    """

    with engine.connect() as conn:
        rows = conn.execute(text(sql), {"case_id": case_id}).fetchall()

    return [{"id": r[0], "case_id": r[1], "filename": r[2]} for r in rows]

