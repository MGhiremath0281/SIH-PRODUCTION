from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user
from app.services.security.rbac import require_role
from app.services.case_code_generator import generate_case_code

# The router is initialized WITHOUT a prefix here.
# The parent API router will add the necessary '/cases' prefix later.
router = APIRouter(tags=["Cases"]) 

@router.post("/create", status_code=status.HTTP_201_CREATED)
def create_case(
    case_name: str, 
    db: Session = Depends(get_db), 
    user=Depends(get_current_user)
):
    """
    Creates a new case in the database. 
    The full path is constructed in the API root file.
    """
    require_role(user, ["Admin", "IO"])

    if len(case_name.strip()) < 3:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Case name too short")

    code = generate_case_code(db)

    # 1. Create and commit the new case
    new_case = models.Case(
        case_name=case_name.strip(), 
        case_code=code, 
        created_by=user.id
    )
    db.add(new_case)
    db.commit()
    db.refresh(new_case)

    # 2. Return the necessary response data
    return {"case_id": new_case.id, "case_code": new_case.case_code}