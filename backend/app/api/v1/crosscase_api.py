from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import TextArtifact

crosscase_bp = APIRouter(prefix="/api/v1/crosscase", tags=["Cross-Case"])

@crosscase_bp.post("/load")
def load_cross_case(payload: dict, db: Session = Depends(get_db)):
    case_ids = payload.get("case_ids", [])
    ufdr_ids = payload.get("ufdr_ids", [])

    q = db.query(TextArtifact)

    if ufdr_ids:
        q = q.filter(TextArtifact.ufdr_id.in_(ufdr_ids))
    elif case_ids:
        q = q.filter(TextArtifact.case_id.in_(case_ids))
    else:
        return {"error": "case_ids or ufdr_ids required"}

    total = q.count()
    sample = q.limit(10).all()

    return {
        "total_text_artifacts": total,
        "sample": [
            {"id": r.id, "type": r.artifact_type, "text": r.text[:150]}
            for r in sample
        ]
    }
