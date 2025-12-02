from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.services.crosscase.timeline_service import get_crosscase_timeline

router = APIRouter(prefix="/api/v1/crosscase", tags=["Crosscase Timeline"])

@router.post("/timeline")
def crosscase_timeline(body: dict, db: Session = Depends(get_db)):
    case_ids = body.get("case_ids", [])
    if not case_ids:
        return {"error": "case_ids required"}

    return get_crosscase_timeline(db, case_ids)
