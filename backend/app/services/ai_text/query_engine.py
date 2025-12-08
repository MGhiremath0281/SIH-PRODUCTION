"""
Production-grade AI → SQL query engine (thread-safe).

Responsibilities:
- Schema introspection
- Build safe prompts for Gemini
- Call Gemini safely (SINGLE attempt, no retries/backoff)
- Insert case_id and ufdr_id filters correctly (FIXED TABLE ALIASING ERROR)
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

from google import genai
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

# We keep the executor for SQL execution, and for enforcing LLM timeout via threads.
executor = ThreadPoolExecutor(max_workers=6)

logger = logging.getLogger("query_engine")
logger.setLevel(logging.INFO)

engine: Engine

# --------------------------------------------------------------------
# INITIALIZATION
# --------------------------------------------------------------------

if GOOGLE_API_KEY in ["YOUR_API_KEY", "YOUR_NEW_AND_VALID_GEMINI_API_KEY_HERE", ""]:
    raise ValueError("Invalid Google API Key. Update app/core/config.py")

# Initialize Gemini client
try:
    client = genai.Client(api_key=GOOGLE_API_KEY)
    logger.info("Gemini client initialized successfully.")
except Exception as e:
    logger.critical("Gemini client initialization failed: %s", e)
    raise

try:
    if "user:password" in DATABASE_URL:
        raise ValueError("DATABASE_URL placeholder detected.")

    # Apply statement_timeout to prevent runaway queries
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
    try:
        full_content = f"{prompt}\n\nUser question:\n{question}"

        # No timeout kwarg here; we enforce timeout via ThreadPoolExecutor.
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=full_content
        )

        sql = (response.text or "").strip()
        sql = sql.replace("```sql", "").replace("```", "").replace("`", "")
        return sql.strip()

    except Exception as e:
        logger.error(f"[Gemini] Error in ask_gemini_raw: {e}")
        return ""


def ask_gemini(question: str, prompt: str, timeout: int = LLM_TIMEOUT) -> str:
    """
    Calls ask_gemini_raw a single time without retries.
    Timeout enforced via ThreadPoolExecutor.
    """
    try:
        future = executor.submit(ask_gemini_raw, question, prompt)
        sql = future.result(timeout=timeout)

        if sql:
            return sql

        logger.error("Gemini returned empty or invalid SQL on single attempt.")

    except FutureTimeoutError:
        future.cancel()
        logger.error(f"[Gemini] Timeout: The single API attempt exceeded {timeout} seconds.")
    except Exception as e:
        logger.error(f"[Gemini] Exception on single attempt: {e}")

    # If the single attempt fails or returns empty/invalid SQL, we fail immediately.
    raise RuntimeError("Gemini failed on single attempt. Check quota or prompt.")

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
# FILTER ALIASING HELPERS
# --------------------------------------------------------------------

ALIAS_PATTERN = re.compile(
    r"(?:FROM|JOIN)\s+(?P<table_name>\w+)\s*(?:AS\s+)?(?P<alias>\w+)",
    re.IGNORECASE
)

def get_alias_map(sql: str) -> Dict[str, str]:
    """
    Detect table aliases ONLY when real alias is present.
    Example supported:
    FROM table AS t
    FROM table t
    JOIN table AS x
    JOIN table y
    """
    alias_map = {}

    pattern = re.compile(
        r"(?:FROM|JOIN)\s+(?:public\.)?(?P<table>\w+)"
        r"(?:\s+AS\s+(?P<alias1>\w+)|\s+(?P<alias2>\w+))",
        re.IGNORECASE
    )

    for m in pattern.finditer(sql):
        table = m.group("table").lower()
        alias = m.group("alias1") or m.group("alias2")
        if alias and alias.lower() != table:
            alias_map[table] = alias.lower()

    return alias_map

def prefix_for_table(sql: str, table: str) -> str:
    alias_map = get_alias_map(sql)
    t = table.lower()
    if t in alias_map:
        return alias_map[t]
    return table


def get_prefixed_column(table_name: str, alias_map: Dict[str, str], column_name: str) -> str:
    """Returns the correct prefix (alias or table name) for a column."""
    alias = alias_map.get(table_name.lower())
    prefix = alias if alias else table_name
    return f"{prefix}.{column_name}"

# --------------------------------------------------------------------
# FILTER INSERTION (UPDATED)
# --------------------------------------------------------------------

order_pattern = re.compile(r"(?i)(\s+ORDER\s+BY|\s+GROUP\s+BY|\s+LIMIT)\b")

def insert_condition(sql: str, cond: str) -> str:
    sql = sql.strip().rstrip(";")

    # Remove broken "where." prefixes from Gemini
    cond = re.sub(r"(?i)\bwhere\.", "", cond).strip()
    cond = re.sub(r"(?i)^where\s+", "", cond).strip()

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

# --------------------------------------------------------------------
# TABLE PRESENCE CHECK
# --------------------------------------------------------------------

def table_in_query(sql: str, table: str) -> bool:
    """
    Returns True ONLY if the table is present in the TOP-LEVEL FROM/JOIN,
    not inside nested subqueries.
    """

    table = table.lower()

    # Extract only the top-level SQL BEFORE any parentheses "("
    # This prevents matching tables inside subqueries.
    top_level_sql = []
    depth = 0
    for ch in sql:
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        else:
            if depth == 0:
                top_level_sql.append(ch)

    top_level_sql = "".join(top_level_sql).lower()

    # Now match only top-level FROM/JOIN tables
    pattern = re.compile(
        rf"\b(from|join)\s+(public\.)?{table}\b",
        re.IGNORECASE
    )

    return bool(pattern.search(top_level_sql))

def prefix_for_table(sql: str, table: str) -> str:
    """Return alias if table is aliased, otherwise table name itself."""
    alias_map = get_alias_map(sql)
    table_lower = table.lower()
    if table_lower in alias_map:
        return alias_map[table_lower]   # alias like t1, t2, etc.
    return table  # fallback if no alias

# --------------------------------------------------------------------
# FILTER APPLICATION
# --------------------------------------------------------------------

def apply_filters(
    sql: str,
    case_id: str,
    ufdr_id: Optional[str],
    tables_case: List[str],
    tables_ufdr: List[str],
    allowed_ufdr_ids: List[int],
) -> str:

    sql = sql.strip().rstrip(";")
    sql_lower = sql.lower()

    # CASE FILTER  (ALWAYS ADD case_id)
    for table in tables_case:
        if table_in_query(sql, table):
            prefix = prefix_for_table(sql, table)
            condition = f"{prefix}.case_id = '{case_id}'"
            sql = insert_condition(sql, condition)
            sql_lower = sql.lower()

    # UFDR SECURITY FILTER (restrict to UFDRs under this case)
    if allowed_ufdr_ids:
        allowed_str = ",".join(str(x) for x in allowed_ufdr_ids)

        for table in tables_ufdr:
            if table_in_query(sql, table):
                prefix = prefix_for_table(sql, table)
                condition = f"{prefix}.ufdr_id IN ({allowed_str})"
                sql = insert_condition(sql, condition)

    # USER REQUESTED SPECIFIC UFDR (optional refinement)
    if ufdr_id is not None:
        try:
            ufid = int(ufdr_id)
        except ValueError:
            ufid = None

        if ufid is not None and ufid in allowed_ufdr_ids:
            for table in tables_ufdr:
                if table_in_query(sql, table):
                    prefix = prefix_for_table(sql, table)
                    condition = f"{prefix}.ufdr_id = {ufid}"
                    sql = insert_condition(sql, condition)
                    sql_lower = sql.lower()

    return sql + ";"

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
    """
    Main pipeline:
    - If `question` is empty → NO Gemini, return error.
    - If `question` already looks like SQL (SELECT/WITH) → NO Gemini, run it directly.
    - Otherwise → single Gemini call to generate SQL.
    """

    # -------------------------
    # Normalize & basic checks (to avoid unnecessary Gemini calls)
    # -------------------------
    question_clean = (question or "").strip()
    if not question_clean:
        logger.warning("Empty question received. Skipping Gemini call.")
        return {
            "sql_raw": "",
            "sql_final": "",
            "result": {
                "columns": ["error"],
                "rows": ["Empty question. No query executed and no Gemini call made."]
            },
        }

    # Detect if user already provided SQL (avoid Gemini in this case)
    is_raw_sql = bool(re.match(r"(?is)^\s*(select|with)\b", question_clean))

    # -------------------------
    # Validate inputs
    # -------------------------
    try:
        case_id = sanitize_input(case_id, is_id=True)
        ufdr_id = sanitize_input(ufdr_id, is_id=True) if ufdr_id else None
    except ValueError as e:
        logger.error(f"Input validation error: {e}")
        return {
            "sql_raw": "",
            "sql_final": "",
            "result": {
                "columns": ["error"],
                "rows": [f"Invalid input: {e}. No Gemini call made."]
            },
        }

    # -------------------------
    # Schema + table mapping
    # -------------------------
    schema_text, schema_df = load_schema(engine)
    tables_case = get_tables_with_column(schema_df, "case_id")
    tables_ufdr = get_tables_with_column(schema_df, "ufdr_id")

    allowed = get_ufdr_ids_for_case(case_id)

    # -------------------------
    # Build LLM prompt
    # -------------------------
    prompt = build_prompt(schema_text, tables_case, tables_ufdr, case_id, ufdr_id)

    # -------------------------
    # Decide how to get SQL: raw vs Gemini
    # -------------------------
    if is_raw_sql:
        # USER PROVIDED SQL → DO NOT CALL GEMINI
        sql_raw = question_clean
        logger.info("User provided raw SQL. Skipping Gemini API call.")
    else:
        # Need Gemini to generate SQL from natural language
        try:
            sql_raw = ask_gemini(question_clean, prompt, timeout=LLM_TIMEOUT)
        except Exception as e:
            logger.error(f"AI Query pipeline failure: {e}")
            raise RuntimeError("Gemini generation timeout or error.")

    # -------------------------
    # SQL Safety Check
    # -------------------------
    if not is_sql_safe(sql_raw):
        logger.warning(f"Blocking unsafe SQL: {sql_raw}")
        return {
            "sql_raw": sql_raw,
            "sql_final": sql_raw,
            "result": {
                "columns": ["message"],
                "rows": ["Query blocked: Unsafe operation detected."]
            },
        }

    # -------------------------
    # Apply Filters (Case/UFDR Security)
    # -------------------------
    sql_filtered = apply_filters(sql_raw, case_id, ufdr_id, tables_case, tables_ufdr, allowed)
    logger.info(f"Generated SQL: {sql_filtered}")

    error_result = None

    # -------------------------
    # Execute SQL
    # -------------------------
    try:
        result = run_sql_and_serialize(sql_filtered, timeout=SQL_EXEC_TIMEOUT)

        return {
            "sql_raw": sql_raw,
            "sql_final": sql_filtered,
            "result": result
        }

    except RuntimeError as e:
        logger.error(f"SQL Execution failure: {e}")
        error_result = {"columns": ["error"], "rows": [f"SQL Execution Error: {e}"]}
    except SQLAlchemyError as e:
        logger.error(f"Database failure: {e}")
        error_result = {"columns": ["error"], "rows": [f"Database Error: {e}"]}
    except Exception as e:
        logger.error(f"Unexpected execution failure: {e}")
        error_result = {"columns": ["error"], "rows": [f"Unexpected Error: {e}"]}

    return {
        "sql_raw": sql_raw,
        "sql_final": sql_filtered,
        "result": error_result
    }

# --------------------------------------------------------------------
# FINAL EXPORT
# --------------------------------------------------------------------
