from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.services.crosscase.ai_report_service import generate_ai_report
from app.api.v1.schemas import CaseIDs   # FIX

router = APIRouter(prefix="/api/v1/crosscase", tags=["CrossCase"])

@router.post("/ai-report")
def ai_report(payload: CaseIDs, db: Session = Depends(get_db)):
    return generate_ai_report(db, payload.case_ids)
