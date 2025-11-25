from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user

router = APIRouter(prefix="/cases/notes", tags=["Case Notes"])


# ===============================
# ADD NOTE + SEND NOTIFICATION
# ===============================
@router.post("/{case_id}")
def add_note(
    case_id: int,
    note: str,
    assign_to_user_id: int | None = None,   # ← NEW
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    case = db.query(models.Case).filter(models.Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # Save note
    entry = models.CaseNote(
        case_id=case_id,
        user_id=current_user.id,
        note=note
    )
    db.add(entry)

    # If assigned → create notification
    if assign_to_user_id:
        officer = db.query(models.User).filter(
            models.User.id == assign_to_user_id
        ).first()

        if officer:
            notif = models.Notification(
                user_id=officer.id,
                title=f"New Note in Case {case.case_code}",
                message=f"{current_user.username}: {note}"
            )
            db.add(notif)

    db.commit()
    db.refresh(entry)

    return {"status": "ok", "note_id": entry.id}


# ===============================
# LIST NOTES
# ===============================
@router.get("/{case_id}")
def list_notes(case_id: int, db: Session = Depends(get_db)):
    return db.query(models.CaseNote).filter(
        models.CaseNote.case_id == case_id
    ).order_by(models.CaseNote.created_at.desc()).all()
