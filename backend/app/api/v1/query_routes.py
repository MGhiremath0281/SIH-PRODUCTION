"""
FastAPI router exposing endpoints for:
- listing cases
- listing UFDR files for a case
- returning schema
- fetching case details (added as requested)
- running AI query (case + ufdr locked)
"""

from typing import Optional, Any, Dict
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.services.ai_text import query_engine

# ❗ NO PREFIX HERE
router = APIRouter(tags=["AI Query"])


# -------------------------
# Pydantic schemas
# -------------------------
class AIQueryRequest(BaseModel):
    case_id: str
    ufdr_id: Optional[str] = None
    question: str


class AIQueryResponse(BaseModel):
    sql_raw: str
    sql_final: str
    result: Dict[str, Any]


# -------------------------
# NEW: CASE DETAILS ENDPOINT
# -------------------------
@router.get("/cases/{case_id}/details")
def case_details(case_id: str):
    """
    Returns full case details for UI display.
    (No changes in any other router)
    """
    try:
        sql = f"SELECT * FROM cases WHERE id = '{case_id}' LIMIT 1;"
        data = query_engine.run_sql_and_serialize(sql)

        if len(data["rows"]) == 0:
            raise HTTPException(status_code=404, detail="Case not found")

        return data["rows"][0]

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching case details: {e}")


# -------------------------
# List all cases
# -------------------------
@router.get("/cases")
def list_cases():
    try:
        data = query_engine.run_sql_and_serialize(
            "SELECT id, case_name FROM cases ORDER BY id;"
        )
        return {"cases": data["rows"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching cases: {e}")


# -------------------------
# UFDR files for a case
# -------------------------
@router.get("/cases/{case_id}/ufdr-files")
def ufdr_files(case_id: str):
    try:
        sql = f"""
            SELECT id, case_id, filename
            FROM ufdr_files
            WHERE case_id = '{case_id}'
            ORDER BY id;
        """
        data = query_engine.run_sql_and_serialize(sql)
        return {"ufdr_files": data["rows"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching UFDR files: {e}")


# -------------------------
# Schema
# -------------------------
@router.get("/schema")
def get_schema():
    try:
        schema_text, schema_df = query_engine.load_schema()
        return {
            "schema_text": schema_text,
            "columns": schema_df.to_dict(orient="records")
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading schema: {e}")


# -------------------------
# AI Query
# -------------------------
@router.post("/ai-query", response_model=AIQueryResponse)
def ai_query(req: AIQueryRequest):
    try:
        # Validate case exists
        c = query_engine.run_sql_and_serialize(
            f"SELECT id FROM cases WHERE id = '{req.case_id}' LIMIT 1;"
        )
        if len(c["rows"]) == 0:
            raise HTTPException(status_code=404, detail="Case ID not found")

        # Validate ufdr_id belongs to case
        if req.ufdr_id:
            u = query_engine.run_sql_and_serialize(
                f"""
                SELECT id FROM ufdr_files
                WHERE id = '{req.ufdr_id}'
                AND case_id = '{req.case_id}'
                LIMIT 1;
                """
            )
            if len(u["rows"]) == 0:
                raise HTTPException(status_code=404, detail="UFDR ID does not belong to this case")

        # Run AI engine
        result = query_engine.generate_and_run(
            question=req.question,
            case_id=req.case_id,
            ufdr_id=req.ufdr_id
        )
        return result

    except HTTPException:
        raise
    except ValueError as ve:
        raise HTTPException(status_code=403, detail=str(ve))
    except Exception as e:
        query_engine.logger.exception("ai-query failed")
        raise HTTPException(status_code=500, detail="Internal server error")
