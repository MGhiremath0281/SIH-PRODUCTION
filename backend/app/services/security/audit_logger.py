# backend/app/services/security/audit_logger.py

from datetime import datetime
from sqlalchemy.orm import Session

from app.db import models


def log_action(
    db: Session,
    user_id: int,
    endpoint: str,
    action: str,
    details: str | None = None,
):
    log = models.AuditLog(
        user_id=user_id,
        endpoint=endpoint,
        action=action,
        timestamp=datetime.utcnow(),
        details=details,
    )
    db.add(log)
    db.commit()
