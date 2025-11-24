from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, select, literal

from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user

router = APIRouter(prefix="/cases/dashboard", tags=["Case Dashboard"])


# =========================
# CASE SUMMARY
# =========================
@router.get("/{case_id}/summary")
def case_summary(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    case = db.query(models.Case).filter(models.Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    if current_user.role == "IO" and case.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    ufdr_ids = select(models.UFDRFile.id).where(
        models.UFDRFile.case_id == case_id
    )

    chats = db.query(func.count(models.ChatMessage.id)).filter(
        models.ChatMessage.ufdr_id.in_(ufdr_ids)
    ).scalar() or 0

    calls = db.query(func.count(models.CallLog.id)).filter(
        models.CallLog.ufdr_id.in_(ufdr_ids)
    ).scalar() or 0

    media = db.query(func.count(models.MediaFile.id)).filter(
        models.MediaFile.ufdr_id.in_(ufdr_ids)
    ).scalar() or 0

    contacts = db.query(func.count(models.Contact.id)).filter(
        models.Contact.ufdr_id.in_(ufdr_ids)
    ).scalar() or 0

    return {
        "case_id": case.id,
        "case_name": case.case_name,
        "case_code": case.case_code,
        "total_chats": chats,
        "total_calls": calls,
        "total_media": media,
        "total_contacts": contacts,
    }


# =========================
# CASE TIMELINE
# =========================
@router.get("/{case_id}/timeline")
def case_timeline(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    case = db.query(models.Case).filter(models.Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    ufdr_ids = select(models.UFDRFile.id).where(
        models.UFDRFile.case_id == case_id
    )

    chats = (
        db.query(
            models.ChatMessage.timestamp.label("time"),
            models.ChatMessage.sender.label("from_user"),
            models.ChatMessage.receiver.label("to_user"),
            models.ChatMessage.text.label("content"),
            literal("chat").label("type"),
        )
        .filter(models.ChatMessage.ufdr_id.in_(ufdr_ids))
    )

    calls = (
        db.query(
            models.CallLog.timestamp.label("time"),
            models.CallLog.caller.label("from_user"),
            models.CallLog.callee.label("to_user"),
            models.CallLog.call_type.label("content"),
            literal("call").label("type"),
        )
        .filter(models.CallLog.ufdr_id.in_(ufdr_ids))
    )

    media = (
        db.query(
            models.MediaFile.created_at.label("time"),
            models.MediaFile.source_file.label("from_user"),
            models.MediaFile.file_type.label("to_user"),
            models.MediaFile.file_path.label("content"),
            literal("media").label("type"),
        )
        .filter(models.MediaFile.ufdr_id.in_(ufdr_ids))
    )

    rows = chats.union_all(calls, media).order_by("time").all()

    events = []
    for r in rows:
        events.append({
            "time": r.time,
            "from_user": r.from_user,
            "to_user": r.to_user,
            "content": r.content,
            "type": r.type
        })

    return {
        "case_id": case_id,
        "total_events": len(events),
        "events": events
    }
