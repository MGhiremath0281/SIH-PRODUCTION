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

    return [
        {
            "id": r.id,
            "type": r.evidence_type,
            "severity": r.severity,   # now CRITICAL / HIGH / MEDIUM / LOW
            "keyword": r.keyword,
            "content": r.content,
            "detected_at": r.detected_at,
        }
        for r in rows
    ]
 