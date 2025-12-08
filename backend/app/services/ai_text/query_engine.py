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

# We keep the executor for SQL execution, even if we drop LLM threading.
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
            f"  If user mentions a specific UFDR ({ufdr_id}), include ufdr_id = {ufdr_id}.\n"
            f"  Otherwise restrict to UFDRs belonging to case {case_id}."
        )
    else:
        ufdr_rule = (
            f"- Tables with ufdr_id: {tables_ufdr_str}\n"
            f"  Always restrict to UFDRs belonging to case {case_id}."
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
        
        # FIX: Removed 'timeout=LLM_TIMEOUT' as it is not a supported keyword argument 
        # for the current Google GenAI SDK's models.generate_content() method.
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
    """
    try:
        # We wrap the API call with a thread executor to enforce the LLM_TIMEOUT
        # since we removed the direct 'timeout' parameter from generate_content().
        future = executor.submit(ask_gemini_raw, question, prompt)
        sql = future.result(timeout=timeout)

        if sql:
            return sql
        
        # If no error, but no SQL (e.g., prompt failed to generate)
        logger.error("Gemini returned empty or invalid SQL on single attempt.")
        
    except FutureTimeoutError:
        future.cancel()
        logger.error(f"[Gemini] Timeout: The single API attempt exceeded {timeout} seconds.")
    except Exception as e:
        # Catches network, quota (429), or other runtime errors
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

# Regex to capture table name and its alias from FROM/JOIN clauses
ALIAS_PATTERN = re.compile(
    r"(?:FROM|JOIN)\s+(?P<table_name>\w+)\s*(?:AS\s+)?(?P<alias>\w+)",
    re.IGNORECASE
)

def get_alias_map(sql: str) -> Dict[str, str]:
    """Extracts a mapping of {full_table_name: alias} from a SQL query."""
    alias_map: Dict[str, str] = {}
    
    for match in ALIAS_PATTERN.finditer(sql):
        table_name = match.group("table_name").lower()
        alias = match.group("alias").lower()
        
        # We only care about aliases that are different from the table name (e.g., table AS t)
        if table_name != alias:
             alias_map[table_name] = alias

    return alias_map


def get_prefixed_column(table_name: str, alias_map: Dict[str, str], column_name: str) -> str:
    """Returns the correct prefix (alias or table name) for a column."""
    
    # Check if the table name exists as a key in the alias map
    alias = alias_map.get(table_name.lower())
    
    # Use the alias if one exists, otherwise use the original table name
    prefix = alias if alias else table_name
    
    return f"{prefix}.{column_name}"

# --------------------------------------------------------------------
# FILTER INSERTION (UPDATED)
# --------------------------------------------------------------------

order_pattern = re.compile(r"(?i)(\s+ORDER\s+BY|\s+GROUP\s+BY|\s+LIMIT)\b")

def insert_condition(sql: str, cond: str) -> str:
    sql = sql.strip().rstrip(";")

    # ❗ FIX: If Gemini generated "where.xxx", remove it
    cond = re.sub(r"(?i)\bwhere\.", "", cond).strip()

    # ❗ FIX: Remove leading "where" keyword errors
    cond = re.sub(r"(?i)^where\s+", "", cond).strip()

    # Identify ORDER/GROUP/LIMIT segment
    m = order_pattern.search(sql)
    if m:
        idx = m.start()
        prefix = sql[:idx].rstrip()
        suffix = sql[idx:]
    else:
        prefix = sql
        suffix = ""

    # Append condition safely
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
    
    # --- Extract all aliases from the raw SQL ---
    alias_map = get_alias_map(sql_clean)
    
    # CASE FILTER: Ensures only data for this case is returned.
    for t in tables_case:
        t_lower = t.lower()
        if f"from {t_lower}" in sql_lower or f"join {t_lower}" in sql_lower:
            prefixed_column = get_prefixed_column(t, alias_map, "case_id")
            
            sql_clean = insert_condition(sql_clean, f"{prefixed_column} = '{case_id}'")
            sql_lower = sql_clean.lower() # Re-evaluate after insertion

    # UFDR SECURITY FILTER: Ensures only UFDRs belonging to the case are allowed.
    if allowed_ufdr_ids:
        allowed_str = ",".join(str(x) for x in allowed_ufdr_ids)
        for t in tables_ufdr:
            t_lower = t.lower()
            if f"from {t_lower}" in sql_lower or f"join {t_lower}" in sql_lower:
                prefixed_column = get_prefixed_column(t, alias_map, "ufdr_id")
                
                sql_clean = insert_condition(sql_clean, f"{prefixed_column} IN ({allowed_str})")
                sql_lower = sql_clean.lower()

    # USER-REQUESTED UFDR FILTER: If the user asked for a specific UFDR ID.
    if ufdr_id:
        try:
            ufid = int(ufdr_id)
            if ufid in allowed_ufdr_ids:
                # Find the first table that has a ufdr_id and is in the query.
                # We only need to apply the specific filter once for the query.
                for t in tables_ufdr:
                    t_lower = t.lower()
                    if f"from {t_lower}" in sql_lower or f"join {t_lower}" in sql_lower:
                        prefixed_column = get_prefixed_column(t, alias_map, "ufdr_id")
                        
                        # Apply the specific UFDR filter and break
                        sql_clean = insert_condition(sql_clean, f"{prefixed_column} = {ufid}")
                        sql_lower = sql_clean.lower()
                        break # <-- Added break to apply filter only once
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
    # We still use the ThreadPoolExecutor for SQL execution to handle timeouts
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
    # -------------------------
    # Validate inputs
    # -------------------------
    case_id = sanitize_input(case_id, is_id=True)
    ufdr_id = sanitize_input(ufdr_id, is_id=True) if ufdr_id else None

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
    # Gemini SQL generation (safe)
    # -------------------------
    try:
        sql_raw = ask_gemini(question, prompt, timeout=LLM_TIMEOUT)
    except Exception as e:
        logger.error(f"AI Query pipeline failure: {e}")
        # If Gemini fails, we raise a standard error
        raise RuntimeError("Gemini generation timeout or error.")

    # -------------------------
    # SQL Safety Check
    # -------------------------
    if not is_sql_safe(sql_raw):
        logger.warning(f"Blocking unsafe SQL: {sql_raw}")
        # Return standardized error response for Pydantic validation
        return {
            "sql_raw": sql_raw,
            "sql_final": sql_raw,
            "result": {"columns": ["message"], "rows": ["Query blocked: Unsafe operation detected."]}
        }

    # -------------------------
    # Apply Filters (Case/UFDR Security)
    # -------------------------
    sql_filtered = apply_filters(sql_raw, case_id, ufdr_id, tables_case, tables_ufdr, allowed)
    logger.info(f"Generated SQL: {sql_filtered}")
    
    # Initialize error_result outside the try block
    error_result = None

    # -------------------------
    # Execute SQL
    # -------------------------
    try:
        result = run_sql_and_serialize(sql_filtered, timeout=SQL_EXEC_TIMEOUT)
        
        # This is the SUCCESS path
        return {
            "sql_raw": sql_raw,
            "sql_final": sql_filtered,
            "result": result
        }
    
    # Standardize all error returns to conform to AIQueryResponse structure
    except RuntimeError as e:
        logger.error(f"SQL Execution failure: {e}")
        error_result = {"columns": ["error"], "rows": [f"SQL Execution Error: {e}"]}
    except SQLAlchemyError as e:
        logger.error(f"Database failure: {e}")
        error_result = {"columns": ["error"], "rows": [f"Database Error: {e}"]}
    except Exception as e:
        logger.error(f"Unexpected execution failure: {e}")
        error_result = {"columns": ["error"], "rows": [f"Unexpected Error: {e}"]}

    # Return the standardized error response for Pydantic validation
    return {
        "sql_raw": sql_raw,
        "sql_final": sql_filtered,
        "result": error_result
    }

# --------------------------------------------------------------------
# FINAL EXPORT
# --------------------------------------------------------------------