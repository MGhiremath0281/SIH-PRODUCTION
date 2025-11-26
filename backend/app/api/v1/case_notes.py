from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user

router = APIRouter(prefix="/cases/notes", tags=["Case Notes"])

@router.post("/{case_id}")
def add_note(case_id: int, note: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    case = db.query(models.Case).filter_by(id=case_id).first()
    if not case:
        raise HTTPException(404, "Case not found")

    entry = models.CaseNote(case_id=case_id, user_id=user.id, note=note)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return {"status": "ok", "note_id": entry.id}

@router.get("/{case_id}")
def list_notes(case_id: int, db: Session = Depends(get_db)):
    return db.query(models.CaseNote).filter_by(case_id=case_id).order_by(models.CaseNote.created_at.desc()).all()
