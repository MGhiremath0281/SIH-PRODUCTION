from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, select

from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user

router = APIRouter(prefix="/cases/charts", tags=["Case Charts"])

# --------------------------------------------------
# Events Count Chart (No change needed here)
# --------------------------------------------------
@router.get("/{case_id}/events-count")
def events_count_chart(case_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    case = db.query(models.Case).filter_by(id=case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # Select UFDR IDs for the given case
    ufdr_ids = select(models.UFDRFile.id).where(models.UFDRFile.case_id == case_id)

    # Count events by type
    chats = db.query(func.count(models.ChatMessage.id)).filter(models.ChatMessage.ufdr_id.in_(ufdr_ids)).scalar() or 0
    calls = db.query(func.count(models.CallLog.id)).filter(models.CallLog.ufdr_id.in_(ufdr_ids)).scalar() or 0
    media = db.query(func.count(models.MediaFile.id)).filter(models.MediaFile.ufdr_id.in_(ufdr_ids)).scalar() or 0

    return {"labels": ["Chats", "Calls", "Media"], "values": [chats, calls, media]}

# --------------------------------------------------
# Timeline Chart (Corrected to Exclude MediaFile)
# --------------------------------------------------
@router.get("/{case_id}/timeline")
def timeline_chart(case_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    # 1. Select the IDs of UFDR files belonging to the case
    ufdr_ids = select(models.UFDRFile.id).where(models.UFDRFile.case_id == case_id)

    # 2. Define subqueries to select the timestamp from only Chat Messages and Call Logs
    
    # Subquery for Chat Messages
    chat_timestamps = select(models.ChatMessage.timestamp.label("timestamp")).\
                      filter(models.ChatMessage.ufdr_id.in_(ufdr_ids))
    
    # Subquery for Call Logs
    call_timestamps = select(models.CallLog.timestamp.label("timestamp")).\
                      filter(models.CallLog.ufdr_id.in_(ufdr_ids))
    
    # 3. UNION ALL the subqueries
    # Only Chat and Call are included, avoiding the AttributeError from MediaFile.
    all_timestamps = chat_timestamps.union_all(call_timestamps).alias('all_timestamps')

    # 4. Query the combined timestamps, group by date, and count the total events per day
    results = (
        db.query(
            func.date(all_timestamps.columns.timestamp).label("day"),
            func.count().label("count"),
        )
        .group_by(func.date(all_timestamps.columns.timestamp))
        .order_by(func.date(all_timestamps.columns.timestamp))
        .all()
    )

    # 5. Format and return the results for the frontend
    return {
        "labels": [str(r.day) for r in results],
        "values": [r.count for r in results]
    }