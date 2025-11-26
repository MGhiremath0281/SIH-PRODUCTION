from datetime import datetime
from sqlalchemy.orm import Session
from app.db import models


def generate_case_code(db: Session) -> str:
    """
    Generates case code in the format:
    CASE-YYYYMMDD-XXXX
    Example: CASE-20251125-0001
    """

    today = datetime.utcnow().strftime("%Y%m%d")

    # Count how many cases already exist today
    count_today = db.query(models.Case).filter(
        models.Case.case_code.like(f"CASE-{today}-%")
    ).count() + 1

    return f"CASE-{today}-{str(count_today).zfill(4)}"
