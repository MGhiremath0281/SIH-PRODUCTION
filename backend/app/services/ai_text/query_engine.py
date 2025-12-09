"""
Production-grade AI → SQL query engine (SMART MODE + SESSION CONTEXT)
Updated for NEW React Frontend (2025)
- ONE Gemini call per query.
- Follow-up queries refine previous SQL.
- Direct SQL → no Gemini.
- Vague queries → error, no Gemini.
- Full UFDR + case_id filter enforcement.
- Compatible with new AIQueryResponse format.
"""

from typing import Optional, Dict, Any, List, Tuple
import logging
import re
import time
from threading import Lock
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.engine import Engine, Result

from google import genai
from app.core.config import settings


# =====================================================================
# CONFIG
# =====================================================================

DATABASE_URL = settings.DATABASE_URL
GOOGLE_API_KEY = settings.GOOGLE_API_KEY
GEMINI_MODEL = "gemini-2.5-flash"

LLM_TIMEOUT = 25
SQL_EXEC_TIMEOUT = 12
MAX_ROWS_RETURN = 2000
PIPELINE_TIMEOUT = 30  # router uses this

executor = ThreadPoolExecutor(max_workers=6)

logger = logging.getLogger("query_engine")
logger.setLevel(logging.INFO)

engine: Engine


# =====================================================================
# SESSION STORE (only keeps last SQL for follow-up)
# =====================================================================

SESSION_TTL = 600  # 10 minute sliding expiration


class SessionData(dict):
    """
    {
        "last_sql": str,
        "last_columns": List[str],
        "timestamp": float
    }
    """
    pass


_session_store: Dict[str, SessionData] = {}
_session_lock = Lock()


def get_session(session_id: Optional[str]) -> Optional[SessionData]:
    """Retrieve a session if exists and not expired."""
    if not session_id:
        return None

    now = time.time()
    with _session_lock:
        sess = _session_store.get(session_id)
        if not sess:
            return None

        if now - sess.get("timestamp", 0) > SESSION_TTL:
            try:
                del _session_store[session_id]
            except KeyError:
                pass
            return None

        # NEW: Extract table context from last_columns for follow-up detection
        if "last_columns" in sess and sess["last_columns"]:
            sess["table_context"] = extract_table_context(sess["last_columns"])
        
        # Refresh sliding TTL
        sess["timestamp"] = now
        return sess


def extract_table_context(columns: List[str]) -> set:
    """Extract table names from column names for context matching."""
    tables = set()
    for col in columns:
        if '_' in col:
            table = col.split('_')[0].lower()
            tables.add(table)
    return tables


def save_session(
    session_id: Optional[str],
    last_sql: str,
    last_columns: Optional[List[str]] = None,
) -> None:
    """Save conversation context for follow-up queries."""
    if not session_id:
        return

    with _session_lock:
        _session_store[session_id] = SessionData(
            last_sql=last_sql,
            last_columns=last_columns or [],
            timestamp=time.time(),
        )


# =====================================================================
# INITIALIZATION (Gemini + PostgreSQL)
# =====================================================================

if GOOGLE_API_KEY in ["", None, "YOUR_API_KEY", "YOUR_NEW_AND_VALID_GEMINI_API_KEY_HERE"]:
    raise ValueError("Invalid GOOGLE_API_KEY in config")

# Gemini init
try:
    client = genai.Client(api_key=GOOGLE_API_KEY)
    logger.info("Gemini client initialized.")
except Exception as e:
    logger.critical("Gemini init failed: %s", e)
    raise

# Database init
try:
    if "user:password" in DATABASE_URL:
        raise ValueError("DATABASE_URL placeholder present")

    connect_args = {
        "options": f"-c statement_timeout={SQL_EXEC_TIMEOUT * 1000}"
    }

    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        future=True,
        connect_args=connect_args,
    )

    with engine.connect() as c:
        c.execute(text("SELECT 1"))

    logger.info("Database connected successfully.")

except Exception as e:
    logger.critical("Database initialization error: %s", e)
    raise
# =====================================================================
# SCHEMA INTROSPECTION
# =====================================================================

def load_schema(engine_ref: Engine = None) -> Tuple[str, pd.DataFrame]:
    """
    Load database schema for Gemini prompt.
    NOTE: Router calls load_schema() with no args, so engine_ref is optional.
    """
    eng = engine_ref or engine

    sql = """
    SELECT table_name, column_name, data_type
    FROM information_schema.columns
    WHERE table_schema='public'
    ORDER BY table_name, ordinal_position;
    """

    with eng.connect() as conn:
        df = pd.read_sql(text(sql), conn)

    lines = []
    for t in df["table_name"].unique():
        cols = df[df["table_name"] == t]["column_name"].tolist()
        lines.append(f"- {t}({', '.join(cols)})")

    schema_text = "\n".join(lines)
    return schema_text, df


def get_tables_with_column(df: pd.DataFrame, column_name: str) -> List[str]:
    """Return list of tables that contain a specific column."""
    return df[df["column_name"] == column_name]["table_name"].unique().tolist()


def get_ufdr_ids_for_case(case_id: str) -> List[int]:
    """Return IDs of UFDR files belonging to a case."""
    sql = "SELECT id FROM ufdr_files WHERE case_id = :cid"
    try:
        with engine.connect() as conn:
            rows = conn.execute(text(sql), {"cid": case_id}).fetchall()
        return [r[0] for r in rows]
    except Exception:
        logger.exception("Failed to load UFDR IDs")
        return []


# =====================================================================
# PROMPT BUILDING (FOR GEMINI — ONE CALL PER QUERY)
# =====================================================================

def build_initial_prompt(
    schema_text: str,
    tables_case: List[str],
    tables_ufdr: List[str],
    case_id: str,
    ufdr_id: Optional[str]
) -> str:
    """
    Prompt for FIRST natural-language query.
    """
    tables_case_str = ", ".join(tables_case) or "None"
    tables_ufdr_str = ", ".join(tables_ufdr) or "None"

    if ufdr_id:
        ufdr_rule = (
            f"- Tables with ufdr_id: {tables_ufdr_str}\n"
            f"  If user explicitly mentions UFDR {ufdr_id}, include ufdr_id = {ufdr_id}.\n"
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

RULES:
1. DO NOT add case_id filters — system injects them.
2. DO NOT add ufdr_id filters — system injects them.
3. NEVER generate destructive SQL:
   DROP / DELETE / TRUNCATE / ALTER / UPDATE / INSERT / CREATE.
4. Use valid existing tables/columns only.
5. Use short aliases (1–3 letters): e.g. users u, chat_messages cm.
6. Output must end with a semicolon.

UFDR Security:
- tables with case_id: {tables_case_str} → system injects case_id = '{case_id}'
- tables with ufdr_id: {tables_ufdr_str} → system injects ufdr_id IN (UFDRs in this case)

{ufdr_rule}

Your task: Generate clean SELECT SQL. NO security filters.
"""


def build_followup_prompt(previous_sql: str, refinement: str) -> str:
    """
    Prompt for FOLLOW-UP queries.
    User wants to refine the previous SQL, not start a new query.
    """
    return f"""
You are refining an existing PostgreSQL SELECT query.

PREVIOUS SQL:
{previous_sql}

USER REFINEMENT REQUEST:
{refinement}

RULES:
- Modify the previous SQL (do NOT generate from scratch).
- Keep same FROM/JOIN structure unless user explicitly says otherwise.
- Adjust WHERE / ORDER BY / LIMIT according to refinement.
- DO NOT add case_id or ufdr_id filters — system injects them.
- Never generate destructive SQL.
- Output ONLY the final SQL, ending with a semicolon.
"""


# =====================================================================
# GEMINI CALL — ALWAYS EXACTLY ONE CALL PER QUERY
# =====================================================================

def ask_gemini_raw(question: str, prompt: str) -> str:
    """Low-level Gemini call."""
    try:
        full_text = f"{prompt}\n\nUser:\n{question}"

        resp = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=full_text
        )

        text_out = (resp.text or "").strip()
        text_out = text_out.replace("```sql", "").replace("```", "").replace("`", "")
        return text_out.strip()

    except Exception as e:
        logger.error(f"[Gemini] Error: {e}")
        return ""


def ask_gemini(question: str, prompt: str, timeout: int = LLM_TIMEOUT) -> str:
    """
    Top-level Gemini call wrapper.
    Ensures:
    - EXACTLY ONE API call
    - Timeout enforced
    """
    future = executor.submit(ask_gemini_raw, question, prompt)

    try:
        sql = future.result(timeout=timeout)
        if not sql:
            raise RuntimeError("Gemini returned empty SQL")
        return sql

    except FutureTimeoutError:
        future.cancel()
        raise RuntimeError("Gemini timed out")

    except Exception as e:
        raise RuntimeError(f"Gemini failed: {e}")


# =====================================================================
# DIRECT SQL DETECTION + FOLLOW-UP DETECTION
# =====================================================================

def is_direct_sql(q: str) -> bool:
    """
    Detect if user wrote SQL directly.
    If true → skip Gemini entirely.
    """
    ql = q.strip().lower()

    if ql.startswith(("select ", "with ", "explain ", "describe ")):
        return True

    if "select" in ql and "from" in ql:
        return True

    if " join " in ql:
        return True

    return False


def should_use_gemini(q: str) -> bool:
    """
    Decide whether to use Gemini for NATURAL LANGUAGE queries.
    """
    q = q.strip()
    if not q:
        return False

    if is_direct_sql(q):
        return False

    if len(q) < 3:
        return False

    words = q.lower().split()
    if len(words) == 1 and words[0] in ["show", "list", "get", "find", "help"]:
        return False

    return True


def is_follow_up(question: str, session: Optional[SessionData]) -> bool:
    """2nd query = Follow-up, 3rd+ = New unless strong refinement."""
    if not session or not session.get("last_sql"):
        return False
    
    q = question.lower().strip()
    if is_direct_sql(q):
        return False
    
    words = q.split()
    if len(words) > 6:
        return False
    
    # REFINEMENT MARKERS
    refinement_markers = {
        'only', 'just', 'filter', 'exclude', 'without', 'except',
        'sort', 'order', 'desc', 'asc', 'group', 'by',
        'limit', 'top', 'first', 'last', 'most', 'least', 'frequent'
    }
    
    refinement_words = {w for w in words if w in refinement_markers}
    
    # RULE 1: 2+ markers = STRONG follow-up (e.g., "most frequent")
    if len(refinement_words) >= 2:
        logger.info(f"STRONG follow-up (2+ markers): {refinement_words}")
        return True
    
    # RULE 2: 1 marker = Weak follow-up (needs table match)
    if len(refinement_words) == 1:
        table_context = session.get("table_context", set())
        query_words = set(q.split())
        overlap = query_words.intersection(table_context)
        if len(overlap) > 0:
            logger.info(f"Weak follow-up with table match: {overlap}")
            return True
        return False
    
    # RULE 3: NO markers = New query (e.g., "show all chats")
    logger.info(f"NO refinement markers: '{q}' → NEW QUERY")
    return False



def table_context_match(query: str, last_columns: List[str]) -> bool:
    """Check if query references same table context."""
    query_words = set(query.lower().split())
    last_tables = set()
    
    for col in last_columns:
        if '_' in col:
            table = col.split('_')[0]
            last_tables.add(table.lower())
    
    overlap = query_words.intersection(last_tables)
    return len(overlap) > 0

# =====================================================================
# RESERVED WORDS + ALIAS HANDLING
# =====================================================================

SQL_RESERVED_WORDS = {
    'select', 'from', 'where', 'join', 'inner', 'left', 'right', 'outer',
    'full', 'on', 'and', 'or', 'not', 'in', 'exists', 'between', 'like',
    'is', 'null', 'as', 'by', 'group', 'order', 'having', 'limit',
    'offset', 'union', 'intersect', 'except', 'case', 'when', 'then',
    'else', 'end', 'distinct', 'all', 'any', 'some', 'using', 'natural',
    'cross', 'values', 'set', 'into', 'table'
}


def get_alias_map(sql: str) -> Dict[str, str]:
    """
    Detect table aliases ONLY for top-level FROM/JOIN.
    Prevents Gemini mistakes like aliasing to SQL keywords.
    """
    alias_map = {}

    # Pattern for FROM table AS alias or FROM table alias
    pattern = re.compile(
        r"(?:FROM|JOIN)\s+"
        r"(?:public\.)?(?P<table>\w+)"
        r"(?:\s+AS\s+(?P<alias1>\w+)"
        r"|\s+(?P<alias2>\w+)(?=\s*(ON|WHERE|JOIN|,|$)))",
        re.IGNORECASE
    )

    for m in pattern.finditer(sql):
        table = m.group("table").lower()
        alias = (m.group("alias1") or m.group("alias2") or "").lower()

        if alias and alias != table and alias not in SQL_RESERVED_WORDS:
            alias_map[table] = alias

    return alias_map


def prefix_for_table(sql: str, table: str) -> str:
    """
    Returns alias for a table if it exists and isn't a SQL keyword.
    Otherwise returns the table name.
    """
    table_lower = table.lower()
    alias_map = get_alias_map(sql)

    if table_lower in alias_map:
        alias = alias_map[table_lower]
        if alias not in SQL_RESERVED_WORDS:
            return alias

    return table


# =====================================================================
# TABLE PRESENCE DETECTION (TOP-LEVEL QUERY ONLY)
# =====================================================================

def table_in_query(sql: str, table: str) -> bool:
    """
    Detect if a table is present in top-level FROM/JOIN.
    Ensures subqueries do NOT trigger unwanted filters.
    """
    table = table.lower()
    depth = 0
    top_sql = []

    for ch in sql:
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        else:
            if depth == 0:
                top_sql.append(ch)

    top_sql = "".join(top_sql).lower()

    pattern = re.compile(
        rf"\b(from|join)\s+(public\.)?{re.escape(table)}\b",
        re.IGNORECASE
    )
    return bool(pattern.search(top_sql))


# =====================================================================
# CONDITION INSERTION (SAFE WHERE INJECTION)
# =====================================================================

order_group_pattern = re.compile(
    r"(?i)\s+(ORDER\s+BY|GROUP\s+BY|HAVING|LIMIT)\b"
)


def insert_condition(sql: str, condition: str) -> str:
    """
    Inject WHERE condition or AND <condition> based on existing SQL.
    """
    sql = sql.strip().rstrip(";")
    condition = condition.strip()
    condition = re.sub(r"(?i)^where\s+", "", condition)

    # Remove bad prefixes like "on.case_id"
    for kw in SQL_RESERVED_WORDS:
        condition = re.sub(
            rf"\b{kw}\.\w+",
            lambda m: m.group(0).split(".")[-1],
            condition,
            flags=re.IGNORECASE
        )

    m = order_group_pattern.search(sql)
    if m:
        pos = m.start()
        prefix = sql[:pos].rstrip()
        suffix = sql[pos:]
    else:
        prefix = sql
        suffix = ""

    if re.search(r"(?i)\bwhere\b", prefix):
        prefix += f" AND {condition}"
    else:
        prefix += f" WHERE {condition}"

    return prefix + suffix + ";"


# =====================================================================
# UFDR SECURITY VALIDATION
# =====================================================================

def verify_ufdr_security(sql: str, tables_ufdr: List[str], case_id: str) -> bool:
    """
    Ensures ANY ufdr table in the SQL includes ufdr_id filtering.
    """
    lower = sql.lower()

    for tbl in tables_ufdr:
        if tbl in lower:
            if "ufdr_id in (" not in lower and "ufdr_id =" not in lower:
                logger.error(f"SECURITY VIOLATION: Missing ufdr_id filter in table {tbl}")
                return False

    return True


# =====================================================================
# SQL SAFETY
# =====================================================================

def is_sql_safe(sql: str) -> bool:
    """Blocks dangerous SQL."""
    blk = ["delete", "drop", "truncate", "alter", "update", "insert", "create"]
    sl = sql.lower()
    return not any(b in sl for b in blk)


def sanitize_input(val: Optional[str], is_id: bool = False) -> Optional[str]:
    """Ensure case/UFDR IDs are safe strings."""
    if val is None:
        return None

    val = str(val).strip()
    if is_id and not re.match(r"^[a-zA-Z0-9_-]+$", val):
        raise ValueError("Invalid ID format")

    return val


# =====================================================================
# FILTER APPLICATION (CRITICAL BUSINESS LOGIC)
# =====================================================================

def apply_filters(
    sql: str,
    case_id: str,
    ufdr_id: Optional[str],
    tables_case: List[str],
    tables_ufdr: List[str],
    allowed_ufdr_ids: List[int]
) -> str:
    """
    Inject security filters:
    1. case_id filter (always)
    2. ufdr_id IN <allowed> filter
    3. optional specific ufdr_id filter
    """
    sql = sql.strip().rstrip(";")
    alias_map = get_alias_map(sql)

    # ------------------------------------------------------
    # 1. CASE FILTER
    # ------------------------------------------------------
    for table in tables_case:
        if table_in_query(sql, table):
            prefix = prefix_for_table(sql, table)
            cond = f"{prefix}.case_id = '{case_id}'"
            sql = insert_condition(sql, cond)
            logger.info(f"Applied CASE filter to {table}: {cond}")

    # ------------------------------------------------------
    # 2. UFDR SECURITY (allowed IDs)
    # ------------------------------------------------------
    if allowed_ufdr_ids:
        allowed_str = ",".join(str(x) for x in allowed_ufdr_ids)
        for table in tables_ufdr:
            if table_in_query(sql, table):
                prefix = prefix_for_table(sql, table)
                cond = f"{prefix}.ufdr_id IN ({allowed_str})"
                sql = insert_condition(sql, cond)
                logger.info(f"Applied UFDR security: {cond}")
    else:
        for table in tables_ufdr:
            if table_in_query(sql, table):
                raise RuntimeError(
                    f"No UFDR files available for case {case_id}, cannot query table {table}"
                )

    # ------------------------------------------------------
    # 3. SPECIFIC UFDR FILTER IF USER SELECTED
    # ------------------------------------------------------
    if ufdr_id:
        try:
            uf_specific = int(ufdr_id)
        except ValueError:
            uf_specific = None

        if uf_specific in allowed_ufdr_ids:
            for table in tables_ufdr:
                if table_in_query(sql, table):
                    prefix = prefix_for_table(sql, table)
                    cond = f"{prefix}.ufdr_id = {uf_specific}"
                    sql = insert_condition(sql, cond)
                    logger.info(f"Applied user UFDR filter: {cond}")

    # ------------------------------------------------------
    # Final validation
    # ------------------------------------------------------
    sql = sql.rstrip(";") + ";"
    if not verify_ufdr_security(sql, tables_ufdr, case_id):
        raise RuntimeError("UFDR security validation failed")

    return sql
# =====================================================================
# SQL EXECUTION HELPERS
# =====================================================================

def _execute_sql_blocking(sql: str, limit: int) -> Dict[str, Any]:
    """
    Run SQL synchronously inside a thread.
    Returns rows + columns, enforces row cap.
    """
    with engine.connect() as conn:
        result: Result = conn.execute(text(sql))

        if not result.returns_rows:
            # Non-select (shouldn't normally happen due to safety)
            return {
                "columns": ["message"],
                "rows": [f"Rows affected: {result.rowcount}"],
                "truncated": False
            }

        cols = list(result.keys())
        rows_raw = result.fetchmany(limit + 1)
        truncated = len(rows_raw) > limit
        rows_raw = rows_raw[:limit]

        # Normalize output
        out_rows = []
        for row in rows_raw:
            values = []
            for v in row:
                if isinstance(v, (bytes, bytearray)):
                    values.append(v.decode(errors="ignore"))
                elif v is None:
                    values.append(None)
                else:
                    try:
                        if pd.isna(v):
                            values.append(None)
                        else:
                            values.append(v)
                    except Exception:
                        values.append(v)
            out_rows.append(dict(zip(cols, values)))

        return {
            "columns": cols,
            "rows": out_rows,
            "truncated": truncated
        }


def run_sql_and_serialize(sql: str, timeout: int = SQL_EXEC_TIMEOUT) -> Dict[str, Any]:
    """
    Executes SQL using thread pool with timeout protection.
    """
    future = executor.submit(_execute_sql_blocking, sql, MAX_ROWS_RETURN)
    try:
        return future.result(timeout=timeout)
    except FutureTimeoutError:
        future.cancel()
        raise RuntimeError("SQL execution timed out")


# =====================================================================
# MAIN PIPELINE (SMART MODE)
# =====================================================================

def generate_and_run(
    question: str,
    case_id: str,
    ufdr_id: Optional[str] = None,
    session_id: Optional[str] = None
):
    """
    THE OFFICIAL PIPELINE USED BY THE NEW FRONTEND.

    Rules:
    - Direct SQL → NO Gemini
    - Natural Language:
        - Follow-up (refinement) if session.last_sql exists → ONE Gemini call w/ refinement prompt
        - Otherwise → ONE Gemini call w/ initial prompt
    - Query too short/vague → reject, NO Gemini call
    - Apply filters → execute SQL → save session → return result
    """

    # ============ Validate input ============
    question_clean = (question or "").strip()
    if not question_clean:
        return {
            "sql_raw": "",
            "sql_final": "",
            "result": {
                "columns": ["error"],
                "rows": ["Empty query. Enter SQL or natural language request."]
            }
        }

    try:
        case_id = sanitize_input(case_id, is_id=True)
        ufdr_id = sanitize_input(ufdr_id, is_id=True) if ufdr_id else None
    except ValueError as e:
        return {
            "sql_raw": "",
            "sql_final": "",
            "result": {"columns": ["error"], "rows": [str(e)]}
        }

    # ============ Load schema (local, no LLM) ============
    schema_text, schema_df = load_schema(engine)
    tables_case = get_tables_with_column(schema_df, "case_id")
    tables_ufdr = get_tables_with_column(schema_df, "ufdr_id")
    allowed_ufdr_ids = get_ufdr_ids_for_case(case_id)

    # ============ Load session ============
    session = get_session(session_id)

    # ============ NEW: Context Reset Logic ============
    if session and session.get("last_sql"):
        if not is_follow_up(question_clean, session):
            session = None
            logger.info("New context detected → fresh SQL generation")

    # ============ Determine SQL generation path ============
    if is_direct_sql(question_clean):
        # User wrote SQL directly — skip LLM completely
        logger.info("DIRECT SQL detected → skipping Gemini")
        sql_raw = question_clean

    else:
        # Natural language path
        if session and session.get("last_sql") and is_follow_up(question_clean, session):
            # FOLLOW-UP query
            logger.info("FOLLOW-UP detected → refining previous SQL using Gemini")

            followup_prompt = build_followup_prompt(
                previous_sql=session["last_sql"],
                refinement=question_clean
            )

            try:
                sql_raw = ask_gemini(question_clean, followup_prompt)
            except Exception as e:
                return {
                    "sql_raw": "",
                    "sql_final": "",
                    "result": {
                        "columns": ["error"],
                        "rows": [f"Follow-up refinement failed: {str(e)}"]
                    }
                }

        elif should_use_gemini(question_clean):
            # Fresh NATURAL LANGUAGE query — ONE Gemini call
            logger.info("NEW natural-language query → single Gemini call")

            initial_prompt = build_initial_prompt(
                schema_text, tables_case, tables_ufdr, case_id, ufdr_id
            )

            try:
                sql_raw = ask_gemini(question_clean, initial_prompt)
            except Exception as e:
                return {
                    "sql_raw": "",
                    "sql_final": "",
                    "result": {
                        "columns": ["error"],
                        "rows": [f"AI generation failed: {str(e)}"]
                    }
                }

        else:
            # Too short / too vague
            logger.info("Query too vague or too short → no Gemini")
            return {
                "sql_raw": "",
                "sql_final": "",
                "result": {
                    "columns": ["error"],
                    "rows": [
                        "Your query is too short/vague. Please provide a clearer question "
                        "or full SQL SELECT statement."
                    ]
                }
            }

    # ============ SQL safety check ============
    if not is_sql_safe(sql_raw):
        return {
            "sql_raw": sql_raw,
            "sql_final": sql_raw,
            "result": {
                "columns": ["error"],
                "rows": ["Query blocked: Unsafe SQL detected."]
            }
        }

    # ============ Apply SECURITY FILTERS ============
    try:
        sql_filtered = apply_filters(
            sql_raw, case_id, ufdr_id,
            tables_case, tables_ufdr,
            allowed_ufdr_ids
        )
    except Exception as e:
        return {
            "sql_raw": sql_raw,
            "sql_final": "",
            "result": {"columns": ["error"], "rows": [str(e)]}
        }

    # ============ Execute SQL ============
    try:
        result = run_sql_and_serialize(sql_filtered)

    except Exception as e:
        return {
            "sql_raw": sql_raw,
            "sql_final": sql_filtered,
            "result": {"columns": ["error"], "rows": [str(e)]}
        }

    # ============ Save session context ============
    try:
        save_session(
            session_id,
            last_sql=sql_filtered,
            last_columns=result.get("columns", [])
        )
    except Exception as e:
        logger.error(f"Session save failed: {e}")

    # ============ Return final structured output ============
    return {
        "sql_raw": sql_raw,
        "sql_final": sql_filtered,
        "result": result
    }
