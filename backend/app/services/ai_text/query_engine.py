"""
AI SQL Query Engine service
Provides:
- schema introspection
- safe prompt builder for Gemini
- SQL generation via Gemini
- safe filter insertion (case_id / ufdr_id)
- SQL safety checks (block destructive SQL)
- execution returning JSON-friendly results
- helper to list UFDR files for a given case_id
"""

from app.core.config import settings
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
import pandas as pd
import google.generativeai as genai
import logging
import re
from typing import Optional, Dict, Any, List, Tuple

# ==========================================
#  Load hardcoded config (NO .env needed)
# ==========================================
DATABASE_URL = settings.DATABASE_URL
GOOGLE_API_KEY = settings.GOOGLE_API_KEY

# ==========================================
#  Initialize Gemini
# ==========================================
genai.configure(api_key=GOOGLE_API_KEY)

# Choose model confirmed available
GEMINI_MODEL = "models/gemini-2.5-flash"

# ==========================================
#  Database Engine
# ==========================================
engine = create_engine(DATABASE_URL, future=True)

logger = logging.getLogger("query_engine")
logger.setLevel(logging.INFO)


# =====================================================
# 0. HELPER: GET UFDR FILES FOR A CASE
# =====================================================
def get_ufdr_files_for_case(case_id: str) -> List[Dict[str, Any]]:
    """
    Returns list of UFDR files for the given case_id.

    Example output:
    [
      {"id": 109, "case_id": 61, "filename": "phone.ufdr"},
      {"id": 222, "case_id": 61, "filename": "sdcard.ufdr"}
    ]
    """
    sql = """
    SELECT id, case_id, filename
    FROM ufdr_files
    WHERE case_id = :case_id
    ORDER BY id;
    """

    with engine.connect() as conn:
        result = conn.execute(text(sql), {"case_id": case_id})
        rows = result.fetchall()

    ufdr_list: List[Dict[str, Any]] = []
    for r in rows:
        ufdr_list.append(
            {
                "id": r[0],
                "case_id": r[1],
                "filename": r[2],
            }
        )
    return ufdr_list


# =====================================================
# 1. SCHEMA INTROSPECTION
# =====================================================
def load_schema() -> Tuple[str, pd.DataFrame]:
    """Pull table/column list from information_schema and prepare a schema prompt."""
    sql = """
    SELECT table_name, column_name, data_type
    FROM information_schema.columns
    WHERE table_schema = 'public'
    ORDER BY table_name, ordinal_position;
    """
    df = pd.read_sql(sql, engine)

    schema_text = ""
    for table in df["table_name"].unique():
        cols = df[df["table_name"] == table]["column_name"].tolist()
        schema_text += f"- {table}({', '.join(cols)})\n"

    return schema_text, df


def get_tables_with_column(schema_df: pd.DataFrame, column_name: str) -> List[str]:
    """Return list of table names that contain the given column."""
    return (
        schema_df[schema_df["column_name"] == column_name]["table_name"]
        .unique()
        .tolist()
    )


# =====================================================
# 2. GEMINI SQL GENERATION
# =====================================================
def build_prompt(
    schema_text: str,
    tables_case: List[str],
    tables_ufdr: List[str],
    case_id: str,
    ufdr_id: Optional[str],
) -> str:
    """Build instruction prompt for Gemini to always respect schema & filter rules."""

    tables_case_str = ", ".join(tables_case) if tables_case else "None"
    tables_ufdr_str = ", ".join(tables_ufdr) if tables_ufdr else "None"

    prompt = f"""
You are a PostgreSQL SQL generator. Output ONLY valid SQL (no markdown, no explanation, no comments).

Database schema:
{schema_text}

FILTER RULES:
- Tables with case_id: {tables_case_str}
  Always restrict results to case_id = '{case_id}'.

- Tables with ufdr_id: {tables_ufdr_str}
  Always restrict results to ufdr_id = '{ufdr_id}'.

Rules:
- If WHERE exists → append filters using AND.
- If no WHERE → create WHERE with filters.
- Only add filters to tables that actually have those columns.
- Do NOT generate DROP/DELETE/TRUNCATE/ALTER/UPDATE/INSERT/CREATE.
- Do NOT hallucinate table/column names.
- Output only pure SQL.
"""
    return prompt


def ask_gemini(question: str, prompt: str) -> str:
    """Call Gemini → return SQL string (cleaned)."""

    model = genai.GenerativeModel(GEMINI_MODEL)
    resp = model.generate_content([prompt, question])
    sql = resp.text or ""

    # Clean formatting artifacts from LLM output
    sql = (
        sql.replace("```sql", "")
        .replace("```", "")
        .replace("`", "")
        .strip()
    )
    return sql


# =====================================================
# 3. SQL SAFETY
# =====================================================
def is_sql_safe(sql: str) -> bool:
    """Block destructive SQL."""
    forbidden = [
        " delete ",
        " drop ",
        " truncate ",
        " alter ",
        " update ",
        " insert ",
        " create ",
    ]
    check = sql.lower()
    return not any(bad in check for bad in forbidden)


# =====================================================
# 4. FILTER INSERTION (case_id + ufdr_id)
# =====================================================
def insert_condition(sql: str, condition: str) -> str:
    """
    Insert WHERE or AND depending on SQL presence.
    Place before ORDER/GROUP/LIMIT if they exist.
    """
    sql = sql.strip()
    order_pattern = re.compile(r"(?i)\b(order\s+by|group\s+by|limit)\b")

    # If WHERE exists
    if re.search(r"(?i)\bwhere\b", sql):
        return order_pattern.sub(lambda m: f" AND {condition} {m.group(1)}", sql, 1)
    else:
        # No WHERE → insert WHERE before ORDER/GROUP/LIMIT or at end
        return order_pattern.sub(
            lambda m: f" WHERE {condition} {m.group(1)}",
            sql,
            1,
        )


def apply_filters(
    sql: str,
    case_id: str,
    ufdr_id: Optional[str],
    tables_case: List[str],
    tables_ufdr: List[str],
) -> str:
    """Apply filters only to tables that contain those columns."""
    sql = sql.strip().rstrip(";")
    sql_lower = sql.lower()

    # Apply case_id filters
    for table in tables_case:
        if f"from {table}" in sql_lower or f"join {table}" in sql_lower:
            condition = f"{table}.case_id = '{case_id}'"
            sql = insert_condition(sql, condition)
            sql_lower = sql.lower()

    # Apply ufdr_id filters
    if ufdr_id:
        for table in tables_ufdr:
            if f"from {table}" in sql_lower or f"join {table}" in sql_lower:
                condition = f"{table}.ufdr_id = '{ufdr_id}'"
                sql = insert_condition(sql, condition)
                sql_lower = sql.lower()

    return sql + ";"


# =====================================================
# 5. SQL EXECUTION
# =====================================================
def run_sql_and_serialize(sql: str) -> Dict[str, Any]:
    """Execute SQL and convert results into JSON-serializable format."""
    try:
        with engine.connect() as conn:
            result = conn.execute(text(sql))
            rows = result.fetchall()
            cols = list(result.keys())

            output = []
            for row in rows:
                row_dict = {}
                for col, val in zip(cols, row):
                    if isinstance(val, (bytes, bytearray)):
                        row_dict[col] = val.decode(errors="ignore")
                    elif pd.isna(val):
                        row_dict[col] = None
                    elif isinstance(val, (int, float, bool, str)):
                        row_dict[col] = val
                    else:
                        row_dict[col] = str(val)
                output.append(row_dict)

            return {"columns": cols, "rows": output}

    except SQLAlchemyError:
        logger.exception("SQL execution error")
        raise


# =====================================================
# 6. MAIN PIPELINE
# =====================================================
def generate_and_run(
    question: str, case_id: str, ufdr_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Main end-to-end pipeline:
    - load schema
    - build prompt
    - ask Gemini
    - apply filters
    - safety check
    - execute

    NOTE:
    - If you just want UFDR list for a case (like in your Streamlit code),
      call get_ufdr_files_for_case(case_id) directly instead of this.
    """

    schema_text, schema_df = load_schema()
    tables_case = get_tables_with_column(schema_df, "case_id")
    tables_ufdr = get_tables_with_column(schema_df, "ufdr_id")

    prompt = build_prompt(
        schema_text, tables_case, tables_ufdr, case_id, ufdr_id
    )

    sql_raw = ask_gemini(question, prompt)
    sql_final = apply_filters(
        sql_raw, case_id, ufdr_id, tables_case, tables_ufdr
    )

    if not is_sql_safe(sql_final):
        logger.warning(f"Unsafe SQL blocked: {sql_final}")
        raise ValueError(
            "Unsafe SQL detected. Destructive queries are forbidden."
        )

    result = run_sql_and_serialize(sql_final)

    return {
        "sql_raw": sql_raw,
        "sql_final": sql_final,
        "result": result,
    }
