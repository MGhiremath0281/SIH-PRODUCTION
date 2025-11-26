from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, select, literal

from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user

router = APIRouter(prefix="/cases/dashboard", tags=["Case Dashboard"])

@router.get("/{case_id}/summary")
def case_summary(case_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    case = db.query(models.Case).filter_by(id=case_id).first()
    if not case:
        raise HTTPException(404, "Case not found")

    ufdr_ids = select(models.UFDRFile.id).where(models.UFDRFile.case_id == case_id)

    return {
        "case_id": case.id,
        "case_name": case.case_name,
        "case_code": case.case_code,
        "total_chats": db.query(func.count(models.ChatMessage.id)).filter(models.ChatMessage.ufdr_id.in_(ufdr_ids)).scalar() or 0,
        "total_calls": db.query(func.count(models.CallLog.id)).filter(models.CallLog.ufdr_id.in_(ufdr_ids)).scalar() or 0,
        "total_media": db.query(func.count(models.MediaFile.id)).filter(models.MediaFile.ufdr_id.in_(ufdr_ids)).scalar() or 0,
        "total_contacts": db.query(func.count(models.Contact.id)).filter(models.Contact.ufdr_id.in_(ufdr_ids)).scalar() or 0,
    }
