from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user

router = APIRouter(prefix="/cases/charts", tags=["Case Charts"])


# ============================
# EVENTS COUNT CHART
# ============================
@router.get("/{case_id}/events-count")
def events_count_chart(
    case_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    case = db.query(models.Case).filter(models.Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    ufdr_ids = (
        db.query(models.UFDRFile.id)
        .filter(models.UFDRFile.case_id == case_id)
        .subquery()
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

    return {
        "labels": ["Chats", "Calls", "Media"],
        "values": [chats, calls, media],
    }


# ============================
# TIMELINE CHART (PER DAY)
# ============================
@router.get("/{case_id}/timeline")
def timeline_chart(
    case_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    ufdr_ids = (
        db.query(models.UFDRFile.id)
        .filter(models.UFDRFile.case_id == case_id)
        .subquery()
    )

    results = (
        db.query(
            func.date(models.ChatMessage.timestamp).label("day"),
            func.count(models.ChatMessage.id).label("count"),
        )
        .filter(models.ChatMessage.ufdr_id.in_(ufdr_ids))
        .group_by(func.date(models.ChatMessage.timestamp))
        .order_by(func.date(models.ChatMessage.timestamp))
        .all()
    )

    labels = [str(r.day) for r in results]
    values = [r.count for r in results]

    return {"labels": labels, "values": values}
