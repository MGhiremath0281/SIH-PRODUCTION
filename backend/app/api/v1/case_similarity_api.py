from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.services.crosscase.case_similarity_service import compute_case_similarity

router = APIRouter(prefix="/api/v1/crosscase", tags=["Crosscase"])

@router.post("/case-similarity")
def case_similarity(payload: dict, db: Session = Depends(get_db)):
    case_ids = payload.get("case_ids", [])
    return compute_case_similarity(db, case_ids)
