# app/api/v1/evidence_routes.py

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db import models

router = APIRouter(tags=["Evidence"])   # ❗ No prefix here, main.py adds it.


# ============================================================
# SAVE ANALYSIS
# ============================================================
@router.post("/save-analysis")
def save_analysis(payload: dict, db: Session = Depends(get_db)):
    """
    Save evidence entry (selected rows + notes).
    """

    try:
        new_item = models.AnalysisReport(
            case_id=payload.get("case_id"),
            ufdr_id=payload.get("ufdr_id"),
            query_text=payload.get("query_text"),
            sql_raw=payload.get("sql_raw"),
            sql_final=payload.get("sql_final"),
            result_rows=payload.get("result_rows", []),
            selected_rows=payload.get("selected_rows", []),
            notes=payload.get("notes", "")
        )

        db.add(new_item)
        db.commit()
        db.refresh(new_item)

        return {"status": "success", "analysis_id": new_item.id}

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to save evidence: {e}")


# ============================================================
# LIST EVIDENCE BY CASE
# ============================================================
@router.get("/list/{case_id}")
def list_evidence(case_id: int):
    """
    Return saved evidence for a given case.
    Uses RAW SQL STRING (required by query_engine).
    """

    sql = f"""
        SELECT id, case_id, ufdr_id, query_text, sql_raw, sql_final,
               result_rows, selected_rows, notes, created_at
        FROM analysis_reports
        WHERE case_id = {case_id}
        ORDER BY id DESC;
    """

    try:
        from app.services.ai_text.query_engine import run_sql_and_serialize
        data = run_sql_and_serialize(sql)  # MUST be raw string

        return {"evidence": data["rows"]}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list evidence: {e}")


# ============================================================
# GET SINGLE EVIDENCE
# ============================================================
@router.get("/{evidence_id}")
def get_single_evidence(evidence_id: int):
    """
    Fetch 1 evidence entry — RAW SQL only.
    """

    sql = f"""
        SELECT *
        FROM analysis_reports
        WHERE id = {evidence_id}
        LIMIT 1;
    """

    try:
        from app.services.ai_text.query_engine import run_sql_and_serialize
        data = run_sql_and_serialize(sql)

        if not data["rows"]:
            raise HTTPException(status_code=404, detail="Evidence not found")

        return data["rows"][0]

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch evidence: {e}")
