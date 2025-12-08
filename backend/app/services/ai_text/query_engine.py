"""
Production-grade AI → SQL query engine (thread-safe).
OPTIMIZED: Minimal Gemini API calls - only when absolutely necessary.

Key optimizations:
1. Direct SQL detection (no Gemini)
2. Table name detection (no Gemini)
3. Column-only queries (no Gemini)
4. Too-short queries blocked (no Gemini)
5. Empty/whitespace queries blocked (no Gemini)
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

executor = ThreadPoolExecutor(max_workers=6)

logger = logging.getLogger("query_engine")
logger.setLevel(logging.INFO)

engine: Engine

# --------------------------------------------------------------------
# INITIALIZATION
# --------------------------------------------------------------------

if GOOGLE_API_KEY in ["YOUR_API_KEY", "YOUR_NEW_AND_VALID_GEMINI_API_KEY_HERE", ""]:
    raise ValueError("Invalid Google API Key. Update app/core/config.py")

try:
    client = genai.Client(api_key=GOOGLE_API_KEY)
    logger.info("Gemini client initialized successfully.")
except Exception as e:
    logger.critical("Gemini client initialization failed: %s", e)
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
# ENHANCED SQL DETECTION (Skip Gemini)
# --------------------------------------------------------------------

def is_direct_sql(query: str, schema_df: pd.DataFrame) -> bool:
    """
    Enhanced detection to identify SQL queries WITHOUT calling Gemini.
    Returns True if query is already SQL or SQL-like.
    """
    q = query.strip().lower()
    
    # 1. Starts with SELECT/WITH (actual SQL)
    if q.startswith(("select ", "with ", "explain ", "describe ")):
        return True
    
    # 2. Has SELECT...FROM pattern (strong SQL indicator)
    if re.search(r'\bselect\b.*\bfrom\b', q, re.IGNORECASE):
        return True
    
    # 3. Contains multiple SQL-specific keywords (not just "from" or "where")
    sql_specific = ["select", "join", "group by", "order by", "limit", "having", "union", "intersect"]
    keyword_count = sum(1 for kw in sql_specific if kw in q)
    if keyword_count >= 2:
        return True
    
    # 4. Check for SQL operators and syntax
    sql_patterns = [
        r'\bselect\s+\*',           # SELECT *
        r'\bselect\s+\w+\s*,',      # SELECT col1, col2
        r'\bfrom\s+\w+\s+where\b',  # FROM table WHERE
        r'\bjoin\s+\w+\s+on\b',     # JOIN table ON
        r'\bwhere\s+\w+\s*[=<>]',   # WHERE col = value
        r'\bgroup\s+by\b',          # GROUP BY
        r'\border\s+by\b',          # ORDER BY
    ]
    
    if any(re.search(pattern, q, re.IGNORECASE) for pattern in sql_patterns):
        return True
    
    # 5. Has table name AND SQL structure words together
    tables = set(schema_df["table_name"].str.lower().unique())
    query_words = set(re.findall(r'\b\w+\b', q))
    
    # Check if table is used with FROM/JOIN (SQL context)
    for table in tables:
        if re.search(rf'\b(from|join)\s+{table}\b', q, re.IGNORECASE):
            return True
    
    return False


def is_column_only_query(query: str, schema_df: pd.DataFrame) -> bool:
    """
    Check if query is just column names (e.g., "name, email, phone").
    These can be converted to SQL without Gemini.
    """
    q = query.strip().lower()
    
    # Remove common SQL noise words
    noise_words = {"select", "from", "where", "and", "or", ",", ""}
    words = set(re.split(r'[,\s]+', q)) - noise_words
    
    if not words:
        return False
    
    # Get all column names from schema
    columns = set(schema_df["column_name"].str.lower().unique())
    
    # Check if all words are valid column names
    return words.issubset(columns) and len(words) > 0


def should_skip_gemini(query: str, schema_df: pd.DataFrame) -> Tuple[bool, str]:
    """
    Master function to decide if we should skip Gemini.
    Returns (should_skip: bool, reason: str)
    """
    q = query.strip()
    
    # 1. Empty or too short
    if not q:
        return True, "Empty query"
    
    if len(q) < 3:
        return True, "Query too short (< 3 chars)"
    
    word_count = len(q.split())
    
    # 2. Single word (unless it's a column name for SELECT *)
    if word_count == 1 and not is_column_only_query(q, schema_df):
        return True, "Single word query"
    
    # 3. Already valid SQL
    if is_direct_sql(q, schema_df):
        return True, "Direct SQL detected"
    
    # 4. Column-only query (can convert to SQL)
    if is_column_only_query(q, schema_df):
        return True, "Column-only query"
    
    # 5. Too vague - only very short vague commands
    vague_single_words = {"show", "list", "get", "find", "search", "help"}
    if word_count == 1 and q.lower() in vague_single_words:
        return True, "Query too vague"
    
    # Everything else needs Gemini (natural language)
    return False, ""

# --------------------------------------------------------------------
# PROMPT BUILDING (only called when Gemini is needed)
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
You are a PostgreSQL SQL generator. Output ONLY valid SQL (no markdown, no comments).

Schema:
{schema_text}

CRITICAL RULES:
1. Generate VALID PostgreSQL syntax ONLY
2. ⚠️ DO NOT add case_id filters - the system will automatically add: WHERE case_id = '{case_id}'
3. ⚠️ DO NOT add ufdr_id filters - the system will automatically restrict to UFDRs in this case
4. Use proper table aliases (e.g., 'cm' for chat_messages, 'uf' for ufdr_files)
5. NEVER use SQL keywords (ON, INNER, LEFT, RIGHT, WHERE, etc.) as aliases
6. If joining tables, use SHORT aliases (1-3 chars): users AS u, orders AS o
7. Only use existing table/column names from the schema above
8. Block DROP/DELETE/TRUNCATE/ALTER/UPDATE/INSERT/CREATE operations
9. Output must end with a semicolon

Example of GOOD SQL (notice NO case_id or ufdr_id filters - system adds them):
SELECT cm.sender, cm.receiver, COUNT(*) AS message_count
FROM chat_messages cm
INNER JOIN ufdr_files uf ON cm.ufdr_id = uf.id
GROUP BY cm.sender, cm.receiver
ORDER BY message_count DESC;

Example of BAD SQL (DO NOT generate):
- Adding case_id/ufdr_id filters yourself: WHERE case_id = '...'  ❌
- Using keywords as aliases: FROM table ON, FROM table INNER  ❌
- Missing proper JOIN syntax  ❌
- Using undefined columns  ❌

SECURITY (handled by system automatically):
- Tables with case_id column: {tables_case_str}
  → System adds: WHERE {'{table}'}.case_id = '{case_id}'
  
- Tables with ufdr_id column: {tables_ufdr_str}
  → System adds: WHERE {'{table}'}.ufdr_id IN (only UFDRs for case {case_id})

Your job: Generate clean SQL without security filters. System will add them.
"""

# --------------------------------------------------------------------
# GEMINI CALL (only when absolutely necessary)
# --------------------------------------------------------------------

def ask_gemini_raw(question: str, prompt: str) -> str:
    try:
        full_content = f"{prompt}\n\nUser question:\n{question}"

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
# FILTER ALIASING HELPERS (FIXED)
# --------------------------------------------------------------------

# SQL reserved words that should NEVER be treated as aliases
SQL_RESERVED_WORDS = {
    'select', 'from', 'where', 'join', 'inner', 'left', 'right', 'outer', 'full',
    'on', 'and', 'or', 'not', 'in', 'exists', 'between', 'like', 'is', 'null',
    'as', 'by', 'group', 'order', 'having', 'limit', 'offset', 'union', 'intersect',
    'except', 'case', 'when', 'then', 'else', 'end', 'distinct', 'all', 'any',
    'some', 'using', 'natural', 'cross', 'values', 'set', 'into', 'table'
}

def get_alias_map(sql: str) -> Dict[str, str]:
    """
    Detect table aliases with proper validation.
    CRITICAL: Excludes SQL reserved words from being treated as aliases.
    """
    alias_map = {}
    
    # Pattern to match: FROM/JOIN table_name [AS] alias
    pattern = re.compile(
        r"(?:FROM|JOIN)\s+"                          # FROM or JOIN keyword
        r"(?:public\.)?(?P<table>\w+)"              # Optional schema + table name
        r"(?:\s+AS\s+(?P<alias1>\w+)"               # Explicit AS alias
        r"|\s+(?P<alias2>\w+)(?=\s*(?:ON|WHERE|JOIN|INNER|LEFT|RIGHT|OUTER|,|;|\)|$)))",  # Implicit alias (followed by ON/WHERE/etc)
        re.IGNORECASE | re.MULTILINE
    )
    
    for m in pattern.finditer(sql):
        table = m.group("table").lower()
        alias = (m.group("alias1") or m.group("alias2") or "").lower().strip()
        
        # Validation checks
        if alias and alias != table:
            # CRITICAL: Don't treat SQL keywords as aliases
            if alias not in SQL_RESERVED_WORDS:
                alias_map[table] = alias
    
    return alias_map


def prefix_for_table(sql: str, table: str) -> str:
    """
    Return alias if table is aliased, otherwise table name.
    Safe against SQL keyword confusion.
    """
    alias_map = get_alias_map(sql)
    table_lower = table.lower()
    
    if table_lower in alias_map:
        alias = alias_map[table_lower]
        # Double-check alias isn't a reserved word
        if alias not in SQL_RESERVED_WORDS:
            return alias
    
    return table

# --------------------------------------------------------------------
# FILTER INSERTION (ROBUST VERSION)
# --------------------------------------------------------------------

order_pattern = re.compile(r"(?i)(\s+ORDER\s+BY|\s+GROUP\s+BY|\s+HAVING|\s+LIMIT)\b")

def insert_condition(sql: str, cond: str) -> str:
    """
    Insert WHERE condition into SQL safely.
    Handles: WHERE clause, ORDER BY, GROUP BY, HAVING, LIMIT
    """
    sql = sql.strip().rstrip(";")
    
    # Clean the condition: remove any erroneous prefixes
    cond = cond.strip()
    cond = re.sub(r"(?i)^where\s+", "", cond)  # Remove leading WHERE
    cond = re.sub(r"(?i)\bwhere\.", "", cond)   # Remove "where." prefix
    
    # Validate condition doesn't contain SQL keywords as table prefixes
    # This catches cases like "on.case_id" or "inner.ufdr_id"
    for keyword in SQL_RESERVED_WORDS:
        # Replace "keyword.column" with just "column" (it's likely a mistake)
        cond = re.sub(rf"\b{keyword}\.\w+", lambda m: m.group(0).split('.')[-1], cond, flags=re.IGNORECASE)
    
    # Find where to insert (before ORDER BY, GROUP BY, HAVING, LIMIT)
    m = order_pattern.search(sql)
    if m:
        idx = m.start()
        prefix = sql[:idx].rstrip()
        suffix = sql[idx:]
    else:
        prefix = sql
        suffix = ""
    
    # Check if WHERE already exists in the prefix
    if re.search(r"(?i)\bwhere\b", prefix):
        # Append with AND
        prefix += f" AND {cond}"
    else:
        # Create new WHERE clause
        prefix += f" WHERE {cond}"
    
    return prefix + suffix + ";"

# --------------------------------------------------------------------
# TABLE PRESENCE CHECK (IMPROVED)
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
    # Must be followed by space, alias, ON, WHERE, or another clause
    pattern = re.compile(
        rf"\b(from|join)\s+(public\.)?{re.escape(table)}\b"
        rf"(?=\s+(?:as\s+\w+|\w+\s+on|on|where|inner|left|right|,|;|$))",
        re.IGNORECASE
    )
    
    return bool(pattern.search(top_level_sql))

# --------------------------------------------------------------------
# FILTER APPLICATION (COMPLETELY REWRITTEN FOR SAFETY)
# --------------------------------------------------------------------

def verify_ufdr_security(sql: str, tables_ufdr: List[str], case_id: str) -> bool:
    """
    Verify that all UFDR-related tables have proper security filters.
    Returns True if secure, False if vulnerable.
    """
    sql_lower = sql.lower()
    
    for table in tables_ufdr:
        if table_in_query(sql, table):
            # Check if this table has ufdr_id filter
            has_filter = (
                f"{table}.ufdr_id in" in sql_lower or 
                f"{table}.ufdr_id =" in sql_lower or
                any(f"{alias}.ufdr_id in" in sql_lower or f"{alias}.ufdr_id =" in sql_lower 
                    for alias in ['cm', 'uf', 'u', 'f', 't', 't1', 't2'])
            )
            
            if not has_filter:
                logger.error(f"SECURITY VIOLATION: Table {table} in query without ufdr_id filter!")
                return False
    
    return True


def apply_filters(
    sql: str,
    case_id: str,
    ufdr_id: Optional[str],
    tables_case: List[str],
    tables_ufdr: List[str],
    allowed_ufdr_ids: List[int],
) -> str:
    """
    Apply security filters to SQL query.
    CRITICAL: Safely handles aliases and prevents SQL keyword confusion.
    """
    
    sql = sql.strip().rstrip(";")
    
    # Get alias map ONCE to avoid repeated parsing
    alias_map = get_alias_map(sql)
    
    # Debug log
    if alias_map:
        logger.info(f"Detected aliases: {alias_map}")
    
    # STEP 1: CASE FILTER (always required for tables with case_id)
    for table in tables_case:
        if table_in_query(sql, table):
            # Get proper prefix (alias or table name)
            table_lower = table.lower()
            if table_lower in alias_map:
                prefix = alias_map[table_lower]
                # Safety check: ensure prefix isn't a reserved word
                if prefix in SQL_RESERVED_WORDS:
                    prefix = table
                    logger.warning(f"Alias '{alias_map[table_lower]}' is SQL keyword, using table name")
            else:
                prefix = table
            
            condition = f"{prefix}.case_id = '{case_id}'"
            sql = insert_condition(sql, condition)
            logger.info(f"Applied case filter to {table}: {condition}")
    
    # STEP 2: UFDR SECURITY FILTER (restrict to UFDRs under this case)
    # CRITICAL: This ensures queries only access UFDRs belonging to the current case
    if allowed_ufdr_ids:
        allowed_str = ",".join(str(x) for x in allowed_ufdr_ids)
        logger.info(f"Allowed UFDR IDs for case {case_id}: {allowed_str}")
        
        for table in tables_ufdr:
            if table_in_query(sql, table):
                # Get proper prefix (alias or table name)
                table_lower = table.lower()
                if table_lower in alias_map:
                    prefix = alias_map[table_lower]
                    # Safety check: ensure prefix isn't a reserved word
                    if prefix in SQL_RESERVED_WORDS:
                        prefix = table
                        logger.warning(f"Alias '{alias_map[table_lower]}' is SQL keyword, using table name")
                else:
                    prefix = table
                
                condition = f"{prefix}.ufdr_id IN ({allowed_str})"
                sql = insert_condition(sql, condition)
                logger.info(f"Applied UFDR security filter to {table}: {condition}")
    else:
        # NO UFDRs for this case - block queries on ufdr-related tables
        logger.warning(f"No UFDRs found for case {case_id}")
        for table in tables_ufdr:
            if table_in_query(sql, table):
                logger.error(f"Query blocked: No UFDRs available for case {case_id}")
                raise RuntimeError(f"No UFDR files found for case {case_id}. Cannot execute query.")
    
    # STEP 3: USER REQUESTED SPECIFIC UFDR (optional refinement)
    if ufdr_id is not None:
        try:
            ufid = int(ufdr_id)
        except ValueError:
            ufid = None
        
        if ufid is not None and ufid in allowed_ufdr_ids:
            for table in tables_ufdr:
                if table_in_query(sql, table):
                    # Get proper prefix (alias or table name)
                    table_lower = table.lower()
                    if table_lower in alias_map:
                        prefix = alias_map[table_lower]
                        # Safety check: ensure prefix isn't a reserved word
                        if prefix in SQL_RESERVED_WORDS:
                            prefix = table
                            logger.warning(f"Alias '{alias_map[table_lower]}' is SQL keyword, using table name")
                    else:
                        prefix = table
                    
                    condition = f"{prefix}.ufdr_id = {ufid}"
                    sql = insert_condition(sql, condition)
                    logger.info(f"Applied specific UFDR filter to {table}: {condition}")
    
    # Clean up any double semicolons
    sql = sql.rstrip(";") + ";"
    
    # FINAL SECURITY CHECK: Verify all UFDR tables are properly filtered
    if not verify_ufdr_security(sql, tables_ufdr, case_id):
        raise RuntimeError("Security validation failed: UFDR tables not properly filtered")
    
    return sql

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
# MAIN PIPELINE (HEAVILY OPTIMIZED)
# --------------------------------------------------------------------

def generate_and_run(question: str, case_id: str, ufdr_id: Optional[str] = None):
    """
    Main pipeline - OPTIMIZED to minimize Gemini API calls.
    
    Gemini is called ONLY when:
    - Query is NOT already SQL
    - Query is NOT column-only
    - Query is NOT too short/vague
    - Query is meaningful natural language
    """

    # -------------------------
    # Input validation
    # -------------------------
    question_clean = (question or "").strip()
    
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
                "rows": [f"Invalid input: {e}"]
            },
        }

    # -------------------------
    # Load schema
    # -------------------------
    schema_text, schema_df = load_schema(engine)
    tables_case = get_tables_with_column(schema_df, "case_id")
    tables_ufdr = get_tables_with_column(schema_df, "ufdr_id")
    allowed = get_ufdr_ids_for_case(case_id)
    
    # Log security context
    logger.info(f"Security context - Case: {case_id}, UFDRs: {allowed}")
    logger.info(f"Tables with case_id: {tables_case}")
    logger.info(f"Tables with ufdr_id: {tables_ufdr}")

    # -------------------------
    # CRITICAL: Check if we should skip Gemini
    # -------------------------
    should_skip, skip_reason = should_skip_gemini(question_clean, schema_df)
    
    if should_skip:
        logger.info(f"🚫 Skipping Gemini: {skip_reason}")
        
        # Handle different skip reasons
        if skip_reason in ["Empty query", "Query too short (< 3 chars)", "Single word query", "Query too vague"]:
            return {
                "sql_raw": "",
                "sql_final": "",
                "result": {
                    "columns": ["error"],
                    "rows": [f"Invalid query: {skip_reason}. Please provide a more detailed question."]
                },
            }
        
        # Direct SQL or column-only: use as-is
        sql_raw = question_clean
        
        # If column-only, convert to SELECT statement
        if skip_reason == "Column-only query":
            # Guess the most likely table (first table with these columns)
            columns = set(re.split(r'[,\s]+', question_clean.lower()))
            columns = columns - {"", "select", "from", "where"}
            
            # Find table with most matching columns
            best_table = None
            max_matches = 0
            for table in schema_df["table_name"].unique():
                table_cols = set(schema_df[schema_df["table_name"] == table]["column_name"].str.lower())
                matches = len(columns & table_cols)
                if matches > max_matches:
                    max_matches = matches
                    best_table = table
            
            if best_table:
                sql_raw = f"SELECT {question_clean} FROM {best_table}"
                logger.info(f"Converted column-only to: {sql_raw}")
    
    else:
        # -------------------------
        # Call Gemini (only if necessary)
        # -------------------------
        logger.info("✅ Calling Gemini: Natural language query detected")
        
        prompt = build_prompt(schema_text, tables_case, tables_ufdr, case_id, ufdr_id)
        
        try:
            sql_raw = ask_gemini(question_clean, prompt, timeout=LLM_TIMEOUT)
        except Exception as e:
            logger.error(f"Gemini error: {e}")
            return {
                "sql_raw": "",
                "sql_final": "",
                "result": {
                    "columns": ["error"],
                    "rows": [f"AI generation failed: {str(e)}"]
                },
            }

    # -------------------------
    # SQL Safety
    # -------------------------
    if not is_sql_safe(sql_raw):
        logger.warning(f"Blocked unsafe SQL: {sql_raw}")
        return {
            "sql_raw": sql_raw,
            "sql_final": sql_raw,
            "result": {
                "columns": ["message"],
                "rows": ["Query blocked: Unsafe SQL operation."]
            },
        }

    # -------------------------
    # Apply security filters
    # -------------------------
    try:
        sql_filtered = apply_filters(sql_raw, case_id, ufdr_id, tables_case, tables_ufdr, allowed)
        logger.info(f"FINAL SQL → {sql_filtered}")
    except RuntimeError as e:
        logger.error(f"Filter application error: {e}")
        return {
            "sql_raw": sql_raw,
            "sql_final": "",
            "result": {
                "columns": ["error"],
                "rows": [str(e)]
            },
        }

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
        logger.error(f"SQL Execution Error: {e}")
        return {
            "sql_raw": sql_raw,
            "sql_final": sql_filtered,
            "result": {"columns": ["error"], "rows": [str(e)]}
        }
    except SQLAlchemyError as e:
        logger.error(f"Database error: {e}")
        return {
            "sql_raw": sql_raw,
            "sql_final": sql_filtered,
            "result": {"columns": ["error"], "rows": [str(e)]}
        }
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        return {
            "sql_raw": sql_raw,
            "sql_final": sql_filtered,
            "result": {"columns": ["error"], "rows": [str(e)]}
        }