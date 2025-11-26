from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user
from app.services.query.nl_query_engine import run_nl_query

router = APIRouter(prefix="/query", tags=["Query"])

@router.get("/search")
def search(case_id: int = Query(...), q: str = Query(...),
           db: Session = Depends(get_db), user=Depends(get_current_user)):

    case = db.query(models.Case).filter_by(id=case_id).first()
    if not case:
        raise HTTPException(404, "Case not found")

    return run_nl_query(db, case_id, q)
