from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user

router = APIRouter(prefix="/heatmap", tags=["Officer Heatmap"])


@router.get("/")
def officer_heatmap(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    data = db.query(
        models.User.id,
        models.User.username,
        func.count(models.Case.id).label("case_count"),
        func.count(models.CaseNote.id).label("notes_count"),
        func.count(models.Notification.id).label("alert_count")
    ).outerjoin(models.Case, models.Case.created_by == models.User.id)\
     .outerjoin(models.CaseNote, models.CaseNote.user_id == models.User.id)\
     .outerjoin(models.Notification, models.Notification.user_id == models.User.id)\
     .group_by(models.User.id)\
     .all()

    # Heat score
    out = []
    for u in data:
        score = (u.case_count * 3) + (u.notes_count * 2) + (u.alert_count * 4)

        out.append({
            "user_id": u.id,
            "officer": u.username,
            "cases": u.case_count,
            "notes": u.notes_count,
            "alerts": u.alert_count,
            "heat_score": score
        })

    return {"heatmap": out}
