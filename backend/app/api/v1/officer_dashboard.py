from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user

router = APIRouter(prefix="/dashboard", tags=["Officer Dashboard"])


@router.get("/summary")
def officer_dashboard(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # Basic stats
    total_cases = db.query(func.count(models.Case.id)).filter(
        models.Case.created_by == current_user.id
    ).scalar() or 0

    total_notes = db.query(func.count(models.CaseNote.id)).filter(
        models.CaseNote.user_id == current_user.id
    ).scalar() or 0

    unread_alerts = db.query(func.count(models.Notification.id)).filter(
        models.Notification.user_id == current_user.id,
        models.Notification.is_read == 0
    ).scalar() or 0

    # Chart data
    chats_per_case = db.query(
        models.Case.case_code,
        func.count(models.ChatMessage.id)
    ).join(models.UFDRFile, models.UFDRFile.case_id == models.Case.id)\
     .join(models.ChatMessage, models.ChatMessage.ufdr_id == models.UFDRFile.id)\
     .filter(models.Case.created_by == current_user.id)\
     .group_by(models.Case.case_code)\
     .all()

    calls_per_case = db.query(
        models.Case.case_code,
        func.count(models.CallLog.id)
    ).join(models.UFDRFile, models.UFDRFile.case_id == models.Case.id)\
     .join(models.CallLog, models.CallLog.ufdr_id == models.UFDRFile.id)\
     .filter(models.Case.created_by == current_user.id)\
     .group_by(models.Case.case_code)\
     .all()

    return {
        "user": current_user.username,
        "stats": {
            "total_cases": total_cases,
            "notes_written": total_notes,
            "unread_alerts": unread_alerts
        },
        "charts": {
            "chats_per_case": [
                {"case": c[0], "count": c[1]} for c in chats_per_case
            ],
            "calls_per_case": [
                {"case": c[0], "count": c[1]} for c in calls_per_case
            ]
        }
    }
