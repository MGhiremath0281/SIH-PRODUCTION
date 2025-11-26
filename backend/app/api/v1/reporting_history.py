from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user

router = APIRouter()

@router.get("/recent-downloads")
def get_recent_report_downloads(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    logs = (
        db.query(models.ReportDownload)
        .filter(models.ReportDownload.user_id == current_user.id)
        .order_by(models.ReportDownload.downloaded_at.desc())
        .limit(10)
        .all()
    )

    return [
        {
            "case_id": l.case_id,
            "report_type": l.report_type,
            "downloaded_at": l.downloaded_at
        }
        for l in logs
    ]
