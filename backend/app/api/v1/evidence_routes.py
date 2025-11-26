# app/api/v1/evidence_routes.py

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user

router = APIRouter(prefix="/evidence", tags=["Evidence"])


@router.get("/case/{case_id}")
def get_evidence(
    case_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    rows = (
        db.query(models.EvidenceFlag)
        .filter_by(case_id=case_id)
        .order_by(models.EvidenceFlag.detected_at.desc())
        .all()
    )

    results = []

    for r in rows:
        raw_severity = (r.severity or "").upper().strip()

        # ✅ STRICT NORMALIZATION
        if raw_severity == "HIGH":
            final_severity = "HIGH"
        else:
            final_severity = "LOW"

        results.append({
            "id": r.id,
            "type": r.evidence_type,
            "severity": final_severity,   # ✅ Always HIGH or LOW only
            "keyword": r.keyword,
            "content": r.content,
            "detected_at": r.detected_at,
        })

    return results
