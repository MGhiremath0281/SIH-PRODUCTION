from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.services.crosscase.chat_similarity_service import compute_chat_similarity

router = APIRouter(prefix="/api/v1/crosscase", tags=["Cross-Case"])

@router.post("/chat-similarity")
def chat_similarity(payload: dict, db: Session = Depends(get_db)):
    case_ids = payload.get("case_ids", [])
    if len(case_ids) != 2:
        return {"error": "Send exactly 2 case_ids"}

    return compute_chat_similarity(db, case_ids)
