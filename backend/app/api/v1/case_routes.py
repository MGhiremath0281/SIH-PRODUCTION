from fastapi import APIRouter, Depends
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
    user=Depends(get_current_user)
):
    require_role(user, ["Admin", "IO"])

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
        "case_code": case.case_code
    }
