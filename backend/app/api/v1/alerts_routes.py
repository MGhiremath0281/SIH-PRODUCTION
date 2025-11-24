from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user

router = APIRouter(prefix="/alerts", tags=["Live Alerts"])


@router.get("/{case_id}")
def get_live_alerts(
    case_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    alerts = (
        db.query(models.LiveAlert)
        .filter(models.LiveAlert.case_id == case_id)
        .order_by(models.LiveAlert.created_at.desc())
        .all()
    )

    return [
        {
            "id": a.id,
            "type": a.alert_type,
            "message": a.message,
            "time": a.created_at,
        }
        for a in alerts
    ]
