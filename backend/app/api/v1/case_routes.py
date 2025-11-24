from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user
from app.services.security.rbac import require_role

router = APIRouter()


@router.post("/create")
def create_case(
    case_name: str,
    case_code: str,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_role(user, ["Admin", "IO"])

    existing = db.query(models.Case).filter(
        models.Case.case_code == case_code
    ).first()

    if existing:
        raise HTTPException(status_code=400, detail="Case code already exists")

    case = models.Case(
        case_name=case_name,
        case_code=case_code,
        created_by=user.id
    )

    db.add(case)
    db.commit()
    db.refresh(case)

    return {
        "case_id": case.id,
        "case_name": case.case_name,
        "case_code": case.case_code
    }
