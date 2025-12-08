"""
Updated FastAPI router for NEW React Frontend integration.
Compatible with:
- Full conversational query interface
- Session correlation
- Chart + Table rendering
- Evidence saving
"""

from typing import Optional, Any, Dict
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from concurrent.futures import TimeoutError as FutureTimeoutError
import logging

# Your AI engine
from app.services.ai_text.query_engine import (
    generate_and_run,
    get_ufdr_ids_for_case,
    load_schema,
    run_sql_and_serialize,
    executor,
)

router = APIRouter(tags=["AI Query"])
logger = logging.getLogger("query_routes")

PIPELINE_TIMEOUT = 30  # Added: router expects this!


# ============================================================
# Pydantic Models for New React UI
# ============================================================
class AIQueryRequest(BaseModel):
    case_id: int
    ufdr_id: Optional[int] = None
    question: str
    session_id: Optional[str] = None   # NEW: React sends this!


class AIQueryResponse(BaseModel):
    sql_raw: str
    sql_final: str
    result: Dict[str, Any]  # rows + columns + truncated


# ============================================================
# LIST CASES
# ============================================================
@router.get("/cases")
def list_cases():
    try:
        sql = "SELECT id, case_name FROM cases ORDER BY id;"
        data = run_sql_and_serialize(sql)
        return {"cases": data["rows"]}

    except Exception as e:
        logger.exception("List cases failed: %s", e)
        raise HTTPException(status_code=500, detail="Failed to load cases")


# ============================================================
# CASE DETAILS
# ============================================================
@router.get("/cases/{case_id}/details")
def case_details(case_id: int):
    """
    Used by React Case Overview section.
    """
    try:
        sql = f"SELECT * FROM cases WHERE id = {case_id} LIMIT 1;"
        data = run_sql_and_serialize(sql)

        if not data["rows"]:
            raise HTTPException(status_code=404, detail="Case not found")

        return data["rows"][0]

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Case detail error: %s", e)
        raise HTTPException(status_code=500, detail="Failed to load case details")


# ============================================================
# LIST UFDR FILES (React expects list of objects)
# ============================================================
@router.get("/cases/{case_id}/ufdr-files")
def list_ufdr_files(case_id: int):
    """
    React expects:
    [
      { "id": 34, "filename": "export.ufdr" },
      { "id": 35, "filename": "chat.ufdr" }
    ]
    """
    try:
        sql = f"SELECT id, filename FROM ufdr_files WHERE case_id = {case_id} ORDER BY id;"
        data = run_sql_and_serialize(sql)

        return {
            "ufdr_files": data["rows"]  # MUST return list of dicts for frontend
        }

    except Exception as e:
        logger.exception("UFDR list error: %s", e)
        raise HTTPException(status_code=500, detail="Failed to load UFDR files")


# ============================================================
# GET SCHEMA (fix broken load_schema usage)
# ============================================================
@router.get("/schema")
def get_schema():
    try:
        schema_text, df = load_schema()
        return {
            "schema_text": schema_text,
            "columns": df.to_dict(orient="records"),
        }

    except Exception as e:
        logger.exception("Schema load failed: %s", e)
        raise HTTPException(status_code=500, detail="Failed to load schema")


# ============================================================
# AI QUERY ENDPOINT (FULL UPDATED VERSION)
# ============================================================
@router.post("/ai-query", response_model=AIQueryResponse)
def ai_query(req: AIQueryRequest):
    """
    NEW FRONTEND CONTRACT:
    {
      case_id,
      ufdr_id,
      question,
      session_id
    }

    Must return:
    {
      "sql_raw": "...",
      "sql_final": "...",
      "result": {
          "rows": [...],
          "columns": [...],
          "truncated": false
      }
    }
    """

    try:
        case_id = int(req.case_id)
        ufdr_id = int(req.ufdr_id) if req.ufdr_id else None

        # ---------------------------------------------------
        # Validate Case
        # ---------------------------------------------------
        case_check = run_sql_and_serialize(
            f"SELECT id FROM cases WHERE id = {case_id} LIMIT 1;"
        )
        if not case_check["rows"]:
            raise HTTPException(status_code=404, detail="Case ID not found")

        # ---------------------------------------------------
        # Validate UFDR (if provided)
        # ---------------------------------------------------
        if ufdr_id:
            ufdr_check = run_sql_and_serialize(
                f"""
                SELECT id FROM ufdr_files
                WHERE id = {ufdr_id} AND case_id = {case_id}
                LIMIT 1;
                """
            )
            if not ufdr_check["rows"]:
                raise HTTPException(
                    status_code=404,
                    detail="UFDR file does not belong to this case",
                )

        # ---------------------------------------------------
        # Dispatch AI Engine
        # ---------------------------------------------------
        future = executor.submit(
            generate_and_run,
            req.question,
            str(case_id),
            str(ufdr_id) if ufdr_id else None,
            req.session_id,   # <-- IMPORTANT: session_id forwarded
        )

        try:
            out = future.result(timeout=PIPELINE_TIMEOUT)
            return out

        except FutureTimeoutError:
            future.cancel()
            raise HTTPException(status_code=504, detail="AI query timed out")

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("AI query failed: %s", e)
        raise HTTPException(status_code=500, detail="AI query failed")
