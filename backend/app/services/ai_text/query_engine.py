"""
Production-grade AI → SQL query engine with INTELLIGENT CACHING
Optimizations:
- Multi-level caching (schema, UFDR mappings, query results)
- Redis-backed distributed cache (with in-memory fallback)
- Query result caching with smart invalidation
- Connection pooling optimization
"""

from typing import Optional, Dict, Any, List, Tuple
import logging
import re
import time
import hashlib
from threading import Lock
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from functools import lru_cache

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.engine import Engine, Result
from sqlalchemy.pool import QueuePool

from google import genai
from app.core.config import settings

# Optional Redis support (graceful fallback to memory cache)
try:
    import redis
    import pickle
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    redis = None

# =====================================================================
# CONFIG
# =====================================================================

DATABASE_URL = settings.DATABASE_URL
GOOGLE_API_KEY = settings.GOOGLE_API_KEY
GEMINI_MODEL = "gemini-2.5-flash"

LLM_TIMEOUT = 25
SQL_EXEC_TIMEOUT = 12
MAX_ROWS_RETURN = 2000
PIPELINE_TIMEOUT = 30

# Cache TTLs (in seconds)
SCHEMA_CACHE_TTL = 3600  # 1 hour
UFDR_CACHE_TTL = 300  # 5 minutes
QUERY_CACHE_TTL = 180  # 3 minutes
SESSION_TTL = 600  # 10 minutes

# Redis configuration (optional)
REDIS_HOST = getattr(settings, 'REDIS_HOST', 'localhost')
REDIS_PORT = getattr(settings, 'REDIS_PORT', 6379)
REDIS_DB = getattr(settings, 'REDIS_DB', 0)

executor = ThreadPoolExecutor(max_workers=8)

logger = logging.getLogger("query_engine")
logger.setLevel(logging.INFO)

engine: Engine


# =====================================================================
# CACHING LAYER
# =====================================================================

class CacheManager:
    """Intelligent multi-tier caching with Redis + Memory."""
    
    def __init__(self):
        self.memory_cache: Dict[str, Tuple[Any, float]] = {}
        self.cache_lock = Lock()
        self.redis_client = None
        
        if REDIS_AVAILABLE:
            try:
                self.redis_client = redis.Redis(
                    host=REDIS_HOST,
                    port=REDIS_PORT,
                    db=REDIS_DB,
                    decode_responses=False,
                    socket_connect_timeout=2
                )
                self.redis_client.ping()
                logger.info("✓ Redis cache connected")
            except Exception as e:
                logger.warning(f"Redis unavailable, using memory cache only: {e}")
                self.redis_client = None
    
    def _make_key(self, namespace: str, key: str) -> str:
        return f"qe:{namespace}:{key}"
    
    def get(self, namespace: str, key: str, ttl: int = 300) -> Optional[Any]:
        cache_key = self._make_key(namespace, key)
        now = time.time()
        
        # L1: Memory cache
        with self.cache_lock:
            if cache_key in self.memory_cache:
                value, expiry = self.memory_cache[cache_key]
                if now < expiry:
                    return value
                else:
                    del self.memory_cache[cache_key]
        
        # L2: Redis cache
        if self.redis_client:
            try:
                data = self.redis_client.get(cache_key)
                if data:
                    value = pickle.loads(data)
                    with self.cache_lock:
                        self.memory_cache[cache_key] = (value, now + ttl)
                    return value
            except Exception as e:
                logger.debug(f"Redis get error: {e}")
        
        return None
    
    def set(self, namespace: str, key: str, value: Any, ttl: int = 300):
        cache_key = self._make_key(namespace, key)
        now = time.time()
        
        with self.cache_lock:
            self.memory_cache[cache_key] = (value, now + ttl)
        
        if self.redis_client:
            try:
                data = pickle.dumps(value)
                self.redis_client.setex(cache_key, ttl, data)
            except Exception as e:
                logger.debug(f"Redis set error: {e}")
    
    def invalidate(self, namespace: str, pattern: str = "*"):
        pattern_key = f"qe:{namespace}:{pattern}"
        with self.cache_lock:
            keys_to_delete = [
                k for k in self.memory_cache.keys()
                if k.startswith(f"qe:{namespace}:")
            ]
            for k in keys_to_delete:
                del self.memory_cache[k]
        
        if self.redis_client:
            try:
                cursor = 0
                while True:
                    cursor, keys = self.redis_client.scan(
                        cursor, match=pattern_key, count=100
                    )
                    if keys:
                        self.redis_client.delete(*keys)
                    if cursor == 0:
                        break
            except Exception as e:
                logger.debug(f"Redis invalidate error: {e}")


cache = CacheManager()


# =====================================================================
# SESSION STORE
# =====================================================================

class SessionData(dict):
    pass


_session_store: Dict[str, SessionData] = {}
_session_lock = Lock()


def extract_table_context(columns: List[str]) -> set:
    tables = set()
    for col in columns:
        col_lower = col.lower()
        if '_' in col_lower:
            parts = col_lower.split('_')
            if len(parts) > 1 and parts[0] not in ['case', 'ufdr']:
                tables.add(parts[0])
    return tables


def get_session(session_id: Optional[str]) -> Optional[SessionData]:
    if not session_id:
        return None
    
    cached = cache.get("session", session_id, SESSION_TTL)
    if cached:
        return cached
    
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
        
        if "last_columns" in sess and sess["last_columns"]:
            sess["table_context"] = extract_table_context(sess["last_columns"])
        
        sess["timestamp"] = now
        cache.set("session", session_id, sess, SESSION_TTL)
        return sess


def save_session(session_id: Optional[str], last_sql: str, last_columns: List[str]):
    if not session_id:
        return
    
    sess = SessionData({
        "last_sql": last_sql,
        "last_columns": last_columns,
        "timestamp": time.time()
    })
    
    with _session_lock:
        _session_store[session_id] = sess
    
    cache.set("session", session_id, sess, SESSION_TTL)


# =====================================================================
# INITIALIZATION
# =====================================================================

if GOOGLE_API_KEY in ["", None, "YOUR_API_KEY", "YOUR_NEW_AND_VALID_GEMINI_API_KEY_HERE"]:
    raise ValueError("Invalid GOOGLE_API_KEY in config")

try:
    client = genai.Client(api_key=GOOGLE_API_KEY)
    logger.info("✓ Gemini client initialized")
except Exception as e:
    logger.critical(f"✗ Gemini init failed: {e}")
    raise

try:
    if "user:password" in DATABASE_URL:
        raise ValueError("DATABASE_URL placeholder present")
    
    engine = create_engine(
        DATABASE_URL,
        poolclass=QueuePool,
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
        pool_recycle=3600,
        echo=False,
        future=True,
        connect_args={
            "options": f"-c statement_timeout={SQL_EXEC_TIMEOUT * 1000}"
        },
    )
    
    with engine.connect() as c:
        c.execute(text("SELECT 1"))
    
    logger.info("✓ Database connected with optimized pooling")

except Exception as e:
    logger.critical(f"✗ Database initialization error: {e}")
    raise


# =====================================================================
# SCHEMA INTROSPECTION (CACHED)
# =====================================================================

@lru_cache(maxsize=1)
def _load_schema_uncached(engine_id: int) -> Tuple[str, pd.DataFrame]:
    sql = """
    SELECT table_name, column_name, data_type
    FROM information_schema.columns
    WHERE table_schema='public'
    ORDER BY table_name, ordinal_position;
    """
    
    with engine.connect() as conn:
        df = pd.read_sql(text(sql), conn)
    
    lines = []
    for t in df["table_name"].unique():
        cols = df[df["table_name"] == t]["column_name"].tolist()
        lines.append(f"- {t}({', '.join(cols)})")
    
    schema_text = "\n".join(lines)
    return schema_text, df


def load_schema(engine_ref: Engine = None) -> Tuple[str, pd.DataFrame]:
    cache_key = f"schema_{int(time.time() // 3600)}"
    
    cached = cache.get("schema", cache_key, SCHEMA_CACHE_TTL)
    if cached:
        logger.debug("Schema loaded from cache")
        return cached
    
    logger.info("Loading fresh schema from database...")
    result = _load_schema_uncached(id(engine))
    cache.set("schema", cache_key, result, SCHEMA_CACHE_TTL)
    
    return result


def get_tables_with_column(df: pd.DataFrame, column_name: str) -> List[str]:
    return df[df["column_name"] == column_name]["table_name"].unique().tolist()


def get_ufdr_ids_for_case(case_id: str) -> List[int]:
    cache_key = f"case_{case_id}"
    
    cached = cache.get("ufdr", cache_key, UFDR_CACHE_TTL)
    if cached is not None:
        logger.debug(f"UFDR IDs for case {case_id} loaded from cache")
        return cached
    
    sql = "SELECT id FROM ufdr_files WHERE case_id = :cid"
    try:
        with engine.connect() as conn:
            rows = conn.execute(text(sql), {"cid": case_id}).fetchall()
        result = [r[0] for r in rows]
        
        cache.set("ufdr", cache_key, result, UFDR_CACHE_TTL)
        logger.info(f"Loaded {len(result)} UFDR IDs for case {case_id}")
        
        return result
    except Exception:
        logger.exception("Failed to load UFDR IDs")
        return []


# =====================================================================
# PROMPT BUILDING
# =====================================================================

def build_initial_prompt(
    schema_text: str,
    tables_case: List[str],
    tables_ufdr: List[str],
    case_id: str,
    ufdr_id: Optional[str]
) -> str:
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
# GEMINI CALLS
# =====================================================================

def ask_gemini_raw(question: str, prompt: str) -> str:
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
# QUERY DETECTION
# =====================================================================

def is_direct_sql(q: str) -> bool:
    ql = q.strip().lower()

    if ql.startswith(("select ", "with ", "explain ", "describe ")):
        return True

    if "select" in ql and "from" in ql:
        return True

    if " join " in ql:
        return True

    return False


def should_use_gemini(q: str) -> bool:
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
    if not session or not session.get("last_sql"):
        return False
    
    q = question.lower().strip()
    if is_direct_sql(q):
        return False
    
    words = q.split()
    if len(words) > 6:
        return False
    
    strong_markers = {'most', 'frequent', 'top', 'only', 'sort', 'group', 'limit'}
    refinement_words = {w for w in words if w in strong_markers}
    
    if len(refinement_words) >= 2:
        logger.info(f"STRONG FOLLOW-UP: {refinement_words} in '{q}'")
        return True
    
    logger.info(f"NEW QUERY: '{q}' (markers: {refinement_words})")
    return False


def table_context_match(query: str, last_columns: List[str]) -> bool:
    query_words = set(query.lower().split())
    last_tables = set()
    
    for col in last_columns:
        if '_' in col:
            table = col.split('_')[0]
            last_tables.add(table.lower())
    
    overlap = query_words.intersection(last_tables)
    return len(overlap) > 0


# =====================================================================
# SQL PARSING HELPERS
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
    alias_map = {}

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
    table_lower = table.lower()
    alias_map = get_alias_map(sql)

    if table_lower in alias_map:
        alias = alias_map[table_lower]
        if alias not in SQL_RESERVED_WORDS:
            return alias

    return table


def table_in_query(sql: str, table: str) -> bool:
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


order_group_pattern = re.compile(
    r"(?i)\s+(ORDER\s+BY|GROUP\s+BY|HAVING|LIMIT)\b"
)


def insert_condition(sql: str, condition: str) -> str:
    sql = sql.strip().rstrip(";")
    condition = condition.strip()
    condition = re.sub(r"(?i)^where\s+", "", condition)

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
# SECURITY & SAFETY
# =====================================================================

def verify_ufdr_security(sql: str, tables_ufdr: List[str], case_id: str) -> bool:
    lower = sql.lower()

    for tbl in tables_ufdr:
        if tbl in lower:
            if "ufdr_id in (" not in lower and "ufdr_id =" not in lower:
                logger.error(f"SECURITY VIOLATION: Missing ufdr_id filter in table {tbl}")
                return False

    return True


def is_sql_safe(sql: str) -> bool:
    blk = ["delete", "drop", "truncate", "alter", "update", "insert", "create"]
    sl = sql.lower()
    return not any(b in sl for b in blk)


def sanitize_input(val: Optional[str], is_id: bool = False) -> Optional[str]:
    if val is None:
        return None

    val = str(val).strip()
    if is_id and not re.match(r"^[a-zA-Z0-9_-]+$", val):
        raise ValueError("Invalid ID format")

    return val


def apply_filters(
    sql: str,
    case_id: str,
    ufdr_id: Optional[str],
    tables_case: List[str],
    tables_ufdr: List[str],
    allowed_ufdr_ids: List[int]
) -> str:
    sql = sql.strip().rstrip(";")
    alias_map = get_alias_map(sql)

    for table in tables_case:
        if table_in_query(sql, table):
            prefix = prefix_for_table(sql, table)
            cond = f"{prefix}.case_id = '{case_id}'"
            sql = insert_condition(sql, cond)
            logger.info(f"Applied CASE filter to {table}: {cond}")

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

    if ufdr_id:
        try:
            uf_specific = int(ufdr_id)
        except ValueError:
            uf_specific = None

        if uf_specific and uf_specific in allowed_ufdr_ids:
            for table in tables_ufdr:
                if table_in_query(sql, table):
                    prefix = prefix_for_table(sql, table)
                    cond = f"{prefix}.ufdr_id = {uf_specific}"
                    sql = insert_condition(sql, cond)
                    logger.info(f"Applied user UFDR filter: {cond}")

    sql = sql.rstrip(";") + ";"
    if not verify_ufdr_security(sql, tables_ufdr, case_id):
        raise RuntimeError("UFDR security validation failed")

    return sql


# =====================================================================
# SQL EXECUTION
# =====================================================================

def _execute_sql_blocking(sql: str, limit: int) -> Dict[str, Any]:
    with engine.connect() as conn:
        result: Result = conn.execute(text(sql))

        if not result.returns_rows:
            return {
                "columns": ["message"],
                "rows": [f"Rows affected: {result.rowcount}"],
                "truncated": False
            }

        cols = list(result.keys())
        rows_raw = result.fetchmany(limit + 1)
        truncated = len(rows_raw) > limit
        rows_raw = rows_raw[:limit]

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
    future = executor.submit(_execute_sql_blocking, sql, MAX_ROWS_RETURN)
    try:
        return future.result(timeout=timeout)
    except FutureTimeoutError:
        future.cancel()
        raise RuntimeError("SQL execution timed out")


# =====================================================================
# QUERY RESULT CACHING
# =====================================================================

def generate_query_hash(sql: str, case_id: str, ufdr_id: Optional[str]) -> str:
    content = f"{sql}|{case_id}|{ufdr_id or ''}"
    return hashlib.sha256(content.encode()).hexdigest()[:16]


def get_cached_query_result(
    sql: str, 
    case_id: str, 
    ufdr_id: Optional[str]
) -> Optional[Dict[str, Any]]:
    query_hash = generate_query_hash(sql, case_id, ufdr_id)
    cached = cache.get("query", query_hash, QUERY_CACHE_TTL)
    if cached:
        logger.info(f"✓ Query result from cache (hash: {query_hash})")
    return cached


def cache_query_result(
    sql: str,
    case_id: str,
    ufdr_id: Optional[str],
    result: Dict[str, Any]
):
    query_hash = generate_query_hash(sql, case_id, ufdr_id)
    cache.set("query", query_hash, result, QUERY_CACHE_TTL)
    logger.info(f"✓ Query result cached (hash: {query_hash})")


# =====================================================================
# MAIN PIPELINE
# =====================================================================

def generate_and_run(
    question: str,
    case_id: str,
    ufdr_id: Optional[str] = None,
    session_id: Optional[str] = None
):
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

    schema_text, schema_df = load_schema(engine)
    tables_case = get_tables_with_column(schema_df, "case_id")
    tables_ufdr = get_tables_with_column(schema_df, "ufdr_id")
    allowed_ufdr_ids = get_ufdr_ids_for_case(case_id)

    session = get_session(session_id)

    if session and session.get("last_sql"):
        if not is_follow_up(question_clean, session):
            session = None
            logger.info("New context detected → fresh SQL generation")

    if is_direct_sql(question_clean):
        logger.info("DIRECT SQL detected → skipping Gemini")
        sql_raw = question_clean

    else:
        if session and session.get("last_sql") and is_follow_up(question_clean, session):
            logger.info("FOLLOW-UP detected → refining previous SQL")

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

    if not is_sql_safe(sql_raw):
        return {
            "sql_raw": sql_raw,
            "sql_final": sql_raw,
            "result": {
                "columns": ["error"],
                "rows": ["Query blocked: Unsafe SQL detected."]
            }
        }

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

    # CHECK CACHE BEFORE EXECUTING
    cached_result = get_cached_query_result(sql_filtered, case_id, ufdr_id)
    if cached_result:
        return {
            "sql_raw": sql_raw,
            "sql_final": sql_filtered,
            "result": cached_result,
            "cached": True
        }

    try:
        result = run_sql_and_serialize(sql_filtered)
        cache_query_result(sql_filtered, case_id, ufdr_id, result)

    except Exception as e:
        return {
            "sql_raw": sql_raw,
            "sql_final": sql_filtered,
            "result": {"columns": ["error"], "rows": [str(e)]}
        }

    try:
        save_session(
            session_id,
            last_sql=sql_filtered,
            last_columns=result.get("columns", [])
        )
    except Exception as e:
        logger.error(f"Session save failed: {e}")

    return {
        "sql_raw": sql_raw,
        "sql_final": sql_filtered,
        "result": result,
        "cached": False
    }


# =====================================================================
# CACHE MANAGEMENT API
# =====================================================================

def invalidate_case_cache(case_id: str):
    """Invalidate all cache entries for a specific case."""
    cache.invalidate("ufdr", f"case_{case_id}")
    cache.invalidate("query", "*")
    logger.info(f"Invalidated cache for case {case_id}")


def clear_all_caches():
    """Clear all caches (use during maintenance)."""
    cache.invalidate("schema", "*")
    cache.invalidate("ufdr", "*")
    cache.invalidate("query", "*")
    cache.invalidate("session", "*")
    logger.info("All caches cleared")


def get_cache_stats() -> Dict[str, Any]:
    """Get cache statistics."""
    with cache.cache_lock:
        memory_count = len(cache.memory_cache)
    
    redis_info = {}
    if cache.redis_client:
        try:
            redis_info = cache.redis_client.info("stats")
        except:
            pass
    
    return {
        "memory_cache_entries": memory_count,
        "redis_available": cache.redis_client is not None,
        "redis_stats": redis_info
    }