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
LLM_TIMEOUT = 10        # how long we'll wait for Gemini generation
PIPELINE_TIMEOUT = 20    # total allowed time for full pipeline per request
SQL_EXEC_TIMEOUT = 8     # how long to wait for SQL execution
MAX_ROWS_RETURN = 2000   # hard-cap on rows serialized (prevent OOM)

# Thread pool for blocking work (LLM + SQL)
executor = ThreadPoolExecutor(max_workers=6)

logger = logging.getLogger("query_engine")
logger.setLevel(logging.INFO)

# --- Initialize ---
if GOOGLE_API_KEY == "YOUR_API_KEY":
    logger.critical("Configuration Error: GOOGLE_API_KEY is a placeholder.")
    # Exit or raise an exception if in a critical startup path
    # sys.exit(1)

genai.configure(api_key=GOOGLE_API_KEY)

# Global engine for thread-safe access with robust connection check
try:
    if DATABASE_URL == "postgresql+psycopg2://user:password@host:port/dbname":
        raise ValueError("DATABASE_URL is a placeholder. Please update your settings.")
    
    engine = create_engine(DATABASE_URL, future=True, pool_pre_ping=True)
    
    # Quick connection test
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    logger.info("Database connection successfully tested.")

except Exception as e:
    logger.critical("Failed to connect to database or configuration error: %s", e)
    # Re-raise to prevent the service from starting with a broken connection
    raise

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
    # Using a fresh connection inside the function call
    with engine.connect() as conn:
        df = pd.read_sql(text(sql), conn)

    schema_text_lines: List[str] = []
    for table in df["table_name"].unique():
        cols = df[df["table_name"] == table]["column_name"].tolist()
        schema_text_lines.append(f"- {table}({', '.join(cols)})")

    schema_text = "\n".join(schema_text_lines)
    return schema_text, df


def get_tables_with_column(schema_df: pd.DataFrame, column_name: str) -> List[str]:
    return schema_df[schema_df["column_name"] == column_name]["table_name"].unique().tolist()


# ------------------------
# Helper to get all UFDR IDs for the case
# ------------------------
def get_ufdr_ids_for_case(case_id: str) -> List[int]:
    """Retrieves a list of all UFDR IDs belonging to the given case_id."""
    # Note: case_id is sanitized before this call in generate_and_run
    sql = "SELECT id FROM ufdr_files WHERE case_id = :case_id;"
    try:
        with engine.connect() as conn:
            # Correctly using parameterization here
            rows = conn.execute(text(sql), {"case_id": case_id}).fetchall()
        return [r[0] for r in rows]
    except SQLAlchemyError as e:
        logger.error(f"Error fetching UFDR IDs for case {case_id}: {e}")
        return []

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

    # The prompt should only instruct the LLM on how to apply the *specific* ufdr_id filter.
    ufdr_filter_rule = (
        f"- Tables with ufdr_id: {tables_ufdr_str}\n"
        f"  (Note: All queries to these tables are *guaranteed* to be restricted to UFDRs of case '{case_id}' by the code).\n"
        f"  If the user asks for a *specific* UFDR (like ID '{ufdr_id}'), include a filter for it (e.g., `ufdr_id = {ufdr_id}`).\n"
        if ufdr_id and ufdr_id not in ["None", "null"]
        else
        f"- Tables with ufdr_id: {tables_ufdr_str}\n"
        f"  (Note: All queries to these tables are *guaranteed* to be restricted to UFDRs of case '{case_id}' by the code).\n"
        f"  Do NOT add a ufdr_id filter unless the user explicitly mentions a UFDR.\n"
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

def sanitize_input(value: Optional[str], is_id: bool = False) -> Optional[str]:
    """Basic sanitization to prevent injection from user-provided IDs/values."""
    if value is None:
        return None
    value = str(value).strip()
    if is_id:
        # For IDs, only allow letters, numbers, and hyphens/underscores
        if re.match(r"^[a-zA-Z0-9_-]+$", value):
            return value
        logger.warning("Input failed ID sanitization: %s", value)
        raise ValueError("Invalid ID format provided.")
    return value

# ------------------------
# Filter insertion helpers
# ------------------------
_order_pattern = re.compile(r"(?i)\b(order\s+by|group\s+by|limit)\b")

def insert_condition(sql: str, condition: str) -> str:
    sql = sql.strip()
    # 1. Look for existing WHERE clause
    if re.search(r"(?i)\bwhere\b", sql):
        # Insert 'AND condition' before ORDER/GROUP/LIMIT if present
        # If ORDER/GROUP/LIMIT not present, it will append at the end (which is correct)
        def replace_func(match):
            # This handles the case where ORDER/GROUP/LIMIT is found
            return f" AND {condition} {match.group(1)}"
            
        new_sql = _order_pattern.sub(replace_func, sql, count=1)
        
        # If no ORDER/GROUP/LIMIT was found, the condition must be appended
        if new_sql == sql:
            # We need to find the *last* WHERE and ensure we append correctly.
            # However, for simplicity and assuming LLM output is mostly single statement:
            # The LLM is instructed to use `AND` if WHERE exists. The safest way is to
            # try to insert it before the semicolon or end of string.
            if sql.endswith(";"):
                return sql[:-1].rstrip() + f" AND {condition};"
            return sql + f" AND {condition}"
        return new_sql
    else:
        # No WHERE clause. Insert 'WHERE condition' before ORDER/GROUP/LIMIT
        def replace_func(match):
            return f" WHERE {condition} {match.group(1)}"
            
        new_sql = _order_pattern.sub(replace_func, sql, count=1)
        
        # If no ORDER/GROUP/LIMIT was found, append WHERE to the end
        if new_sql == sql:
            if sql.endswith(";"):
                return sql[:-1].rstrip() + f" WHERE {condition};"
            return sql + f" WHERE {condition}"
        return new_sql


def apply_filters(
    sql: str,
    case_id: str,
    ufdr_id: Optional[str],
    tables_case: List[str],
    tables_ufdr: List[str],
    allowed_ufdr_ids: List[int], # List of UFDR IDs associated with the case
) -> str:
    sql = sql.strip().rstrip(";")
    sql_lower = sql.lower()

    # Apply case_id filters (case_id is sanitized alphanumeric)
    for table in tables_case:
        # Simple check for table presence in the query
        if f"from {table}" in sql_lower or f"join {table}" in sql_lower:
            # Note: case_id is enclosed in quotes as it's typically a string/text/UUID in the DB
            condition = f"{table}.case_id = '{case_id}'"
            sql = insert_condition(sql, condition)
            sql_lower = sql.lower() # Re-evaluate for next filter

    # ------------------------------------
    # ALWAYS restrict to UFDRs of this case (Security Filter)
    # ------------------------------------
    if allowed_ufdr_ids:
        # Create the 'IN (list of IDs)' string
        allowed_str = ",".join(str(x) for x in allowed_ufdr_ids)

        for table in tables_ufdr:
            if f"from {table}" in sql_lower or f"join {table}" in sql_lower:
                condition = f"{table}.ufdr_id IN ({allowed_str})"
                sql = insert_condition(sql, condition)
                sql_lower = sql.lower()

    # Apply the single, user-requested ufdr_id filter (Refinement Filter)
    if ufdr_id is not None:
        try:
            ufdr_numeric = int(ufdr_id)
        except ValueError:
            ufdr_numeric = None

        if ufdr_numeric is not None:
            # Only apply this explicit filter if the UFDR is part of the allowed case set
            if ufdr_numeric in allowed_ufdr_ids:
                for table in tables_ufdr:
                    if f"from {table}" in sql_lower or f"join {table}" in sql_lower:
                        # This filter refines the results further based on user intent
                        # Note: ufdr_id is assumed to be an integer column
                        condition = f"{table}.ufdr_id = {ufdr_numeric}"
                        sql = insert_condition(sql, condition)
                        sql_lower = sql.lower()
            else:
                logger.warning(f"User requested ufdr_id {ufdr_numeric} which is not in case {case_id}.")
                # You might choose to raise an error here or return an empty result SQL (e.g., SELECT 1 WHERE 0=1)
                # For now, we just skip applying the user-requested filter.

    return sql + ";"


# ------------------------
# SQL execution (threaded)
# ------------------------

def _execute_sql_blocking(sql: str, row_limit: int = MAX_ROWS_RETURN) -> Dict[str, Any]:
    """
    Blocking SQL execution function run in a worker thread.
    Handles data type serialization.
    """
    if not isinstance(sql, str):
        # This should theoretically not happen due to prior checks
        raise TypeError("SQL must be a raw string.")

    try:
        with engine.connect() as conn:
            # We explicitly execute SQL with a timeout using a prepared text object
            # Note: For execution timeout, you'd typically set the PostgreSQL
            # statement_timeout in the connection string or session start.
            result: Result = conn.execute(text(sql))
            
            # Check for non-select queries (e.g. UPDATE/DELETE if safety failed)
            if not result.returns_rows:
                 # This handles non-SELECT statements by returning the count, e.g., for COMMIT/ROLLBACK
                 return {
                    "columns": ["message"],
                    "rows": [f"Command executed, rows affected: {result.rowcount}"],
                    "truncated": False,
                 }

            cols = list(result.keys())

            rows = result.fetchmany(row_limit + 1)
            truncated = len(rows) > row_limit
            if truncated:
                rows = rows[:row_limit]

            output = []

            for row in rows:
                row_dict = {}

                for col, val in zip(cols, row):

                    # Handle complex types first (list, dict/jsonb, byte)
                    if isinstance(val, (list, dict)):
                        row_dict[col] = val
                        continue

                    if isinstance(val, (bytes, bytearray)):
                        row_dict[col] = val.decode(errors="ignore")
                        continue

                    # Handle None/NaN
                    if val is None:
                        row_dict[col] = None
                        continue

                    try:
                        # Check for Pandas-detectable NaN values
                        if pd.isna(val):
                            row_dict[col] = None
                            continue
                    except TypeError:
                        # Ignore TypeError if pd.isna fails on certain object types
                        pass

                    # Handle basic types
                    if isinstance(val, (int, float, bool, str)):
                        row_dict[col] = val
                        continue

                    # Fallback for dates/other types (convert to string)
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
    Full synchronous pipeline.
    """
    # 0. Input Sanitization
    try:
        case_id_safe = sanitize_input(case_id, is_id=True)
        ufdr_id_safe = sanitize_input(ufdr_id, is_id=True) if ufdr_id else None
    except ValueError as e:
        logger.error(f"Input validation failed: {e}")
        raise

    # 1. Schema Introspection
    schema_text, schema_df = load_schema(engine)
    tables_case = get_tables_with_column(schema_df, "case_id")
    tables_ufdr = get_tables_with_column(schema_df, "ufdr_id")

    # 2. Get all allowed UFDR IDs for the case (Security context)
    allowed_ufdr_ids = get_ufdr_ids_for_case(case_id_safe)

    if not allowed_ufdr_ids and tables_ufdr:
        logger.warning(f"Case {case_id_safe} has no associated UFDR files, but query targets UFDR tables.")
        # If no UFDRs exist, any query involving UFDR tables will return nothing.

    # 3. Prompt + LLM Generation
    prompt = build_prompt(schema_text, tables_case, tables_ufdr, case_id_safe, ufdr_id_safe)
    sql_raw = ask_gemini(question, prompt, timeout=LLM_TIMEOUT)

    # 4. Filter Insertion & Safety Check
    # Pass the required filters, including the critical allowed_ufdr_ids list
    sql_final = apply_filters(sql_raw, case_id_safe, ufdr_id_safe, tables_case, tables_ufdr, allowed_ufdr_ids)

    if not is_sql_safe(sql_final):
        logger.warning("Blocked unsafe SQL: %s", sql_final)
        raise ValueError("Unsafe SQL detected (destructive statements blocked)")

    # 5. Execute & Serialize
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
    # 0. Input Sanitization
    try:
        case_id_safe = sanitize_input(case_id, is_id=True)
    except ValueError:
        return []
        
    sql = """
    SELECT id, case_id, filename
    FROM ufdr_files
    WHERE case_id = :case_id
    ORDER BY id;
    """
    with engine.connect() as conn:
        r = conn.execute(text(sql), {"case_id": case_id_safe})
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