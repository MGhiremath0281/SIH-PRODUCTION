from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user

router = APIRouter(prefix="/evidence", tags=["Evidence"])


@router.get("/case/{case_id}")
def get_case_evidence(
    case_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    data = (
        db.query(models.EvidenceFlag)
        .filter(models.EvidenceFlag.case_id == case_id)
        .order_by(models.EvidenceFlag.detected_at.desc())
        .all()
    )

    return [
        {
            "id": e.id,
            "keyword": e.keyword,
            "threat_level": e.threat_level,
            "context": e.context,
            "detected_at": e.detected_at,
            "ufdr_id": e.ufdr_id,
            "message_id": e.message_id,
        }
        for e in data
    ]
