"""
FastAPI router for:
- listing cases
- listing UFDR files for a case
- returning schema
- fetching case details
- running AI query (threaded)
"""

from typing import Optional, Any, Dict
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from concurrent.futures import TimeoutError as FutureTimeoutError

# AI Query Engine services (YOUR ENGINE)
from app.services.ai_text.query_engine import (
    generate_and_run,
    get_ufdr_ids_for_case, # <-- FIX: Changed name to match query_engine.py
    load_schema,
    run_sql_and_serialize,
    executor,
    PIPELINE_TIMEOUT,
)

import logging


router = APIRouter(tags=["AI Query"])
logger = logging.getLogger("query_routes")


# ============================================================
# Pydantic Request/Response Models
# ============================================================
class AIQueryRequest(BaseModel):
    case_id: int
    ufdr_id: Optional[int] = None
    question: str


class AIQueryResponse(BaseModel):
    sql_raw: str
    sql_final: str
    result: Dict[str, Any]


# ============================================================
# CASE DETAILS
# ============================================================
@router.get("/cases/{case_id}/details")
def case_details(case_id: int):
    """
    NO SQLAlchemy text(), ONLY raw SQL strings.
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
        logger.exception("Case details error: %s", e)
        raise HTTPException(status_code=500, detail="Failed to fetch case details")


# ============================================================
# LIST ALL CASES
# ============================================================
@router.get("/cases")
def list_cases():
    try:
        sql = "SELECT id, case_name FROM cases ORDER BY id;"
        data = run_sql_and_serialize(sql)
        return {"cases": data["rows"]}

    except Exception as e:
        logger.exception("List cases error: %s", e)
        raise HTTPException(status_code=500, detail="Failed to load cases")


# ============================================================
# LIST UFDR FILES
# ============================================================
@router.get("/cases/{case_id}/ufdr-files")
def ufdr_files(case_id: int):
    try:
        # FIX: Corrected the function call name and type-cast case_id
        files = get_ufdr_ids_for_case(str(case_id)) 
        return {"ufdr_files": files}

    except Exception as e:
        logger.exception("UFDR fetch error: %s", e)
        raise HTTPException(status_code=500, detail="Failed to load UFDR files")


# ============================================================
# GET SCHEMA
# ============================================================
@router.get("/schema")
def get_schema():
    try:
        # Assuming load_schema works without arguments when called externally
        schema_text, schema_df = load_schema() 
        return {
            "schema_text": schema_text,
            "columns": schema_df.to_dict(orient="records"),
        }

    except Exception as e:
        logger.exception("Schema error: %s", e)
        raise HTTPException(status_code=500, detail="Failed to load schema")


# ============================================================
# AI QUERY ENGINE
# ============================================================
@router.post("/ai-query", response_model=AIQueryResponse)
def ai_query(req: AIQueryRequest):
    """
    Entire pipeline using ONLY raw SQL strings.
    """
    try:
        case_id = int(req.case_id)
        ufdr_id = int(req.ufdr_id) if req.ufdr_id else None

        # --------------------------------------
        # Validate case exists
        # --------------------------------------
        sql_case = f"SELECT id FROM cases WHERE id = {case_id} LIMIT 1;"
        case_chk = run_sql_and_serialize(sql_case)

        if not case_chk["rows"]:
            raise HTTPException(status_code=404, detail="Case ID not found")

        # --------------------------------------
        # Validate UFDR belongs to case
        # --------------------------------------
        if ufdr_id:
            sql_ufdr = f"""
                SELECT id FROM ufdr_files
                WHERE id = {ufdr_id}
                AND case_id = {case_id}
                LIMIT 1;
            """
            ufdr_chk = run_sql_and_serialize(sql_ufdr)

            if not ufdr_chk["rows"]:
                raise HTTPException(
                    status_code=404,
                    detail="UFDR ID does not belong to this case",
                )

        # --------------------------------------
        # Dispatch AI pipeline to thread executor
        # --------------------------------------
        future = executor.submit(
            generate_and_run,
            req.question,
            str(case_id),
            str(ufdr_id) if ufdr_id else None
        )

        try:
            result = future.result(timeout=PIPELINE_TIMEOUT)
            return result

        except FutureTimeoutError:
            future.cancel()
            logger.warning("AI Query Timeout for case=%s", case_id)
            raise HTTPException(status_code=504, detail="AI query timed out")

        except ValueError as ve:
            # For unsafe SQL cases
            raise HTTPException(status_code=400, detail=str(ve))

        except Exception as e:
            logger.exception("AI Query pipeline failure: %s", e)
            raise HTTPException(status_code=500, detail="AI query failed")

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("Unexpected AI query failure: %s", e)
        raise HTTPException(status_code=500, detail="Internal server error")