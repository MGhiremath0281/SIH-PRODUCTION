from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user
from app.services.query.nl_query_engine import run_nl_query

router = APIRouter(prefix="/query", tags=["Natural Language Query"])


@router.get("/search")
def search_case_data(
    case_id: int = Query(...),
    q: str = Query(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    # ✅ Check case existence
    case = db.query(models.Case).filter(models.Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # ✅ Role based restriction
    if current_user.role == "IO" and case.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    # ✅ Execute NL query
    result = run_nl_query(db=db, case_id=case_id, query=q)

    return result
