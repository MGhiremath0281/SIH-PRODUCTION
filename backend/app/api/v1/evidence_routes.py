from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db import models
from sqlalchemy import text
import json

router = APIRouter(tags=["Evidence"])

# ================================
# SAVE ANALYSIS
# ================================
@router.post("/save-analysis")
def save_analysis(payload: dict, db: Session = Depends(get_db)):
    try:
        item = models.AnalysisReport(
            case_id=int(payload["case_id"]),
            ufdr_id=int(payload["ufdr_id"]) if payload["ufdr_id"] else None,
            query_text=payload["query_text"],
            sql_raw=payload["sql_raw"],
            sql_final=payload["sql_final"],
            result_rows=payload["result_rows"],      # JSONB
            selected_rows=payload["selected_rows"],  # JSONB
            notes=payload["notes"],
        )

        db.add(item)
        db.commit()
        db.refresh(item)

        return {"status": "success", "analysis_id": item.id}

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to save analysis: {e}")


# ================================
# LIST EVIDENCE BY CASE
# ================================
@router.get("/list/{case_id}")
def list_evidence(case_id: int, db: Session = Depends(get_db)):
    try:
        sql = text("""
            SELECT id, case_id, ufdr_id, query_text, sql_raw, sql_final,
                   result_rows, selected_rows, notes, created_at
            FROM analysis_reports
            WHERE case_id = :cid
            ORDER BY id DESC;
        """)

        rows = db.execute(sql.bindparams(cid=case_id)).mappings().all()

        # Convert JSONB columns from strings to Python lists/dicts
        parsed = []
        for r in rows:
            parsed.append({
                **r,
                "result_rows": r["result_rows"] or [],
                "selected_rows": r["selected_rows"] or [],
            })

        return {"evidence": parsed}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list evidence: {e}")
