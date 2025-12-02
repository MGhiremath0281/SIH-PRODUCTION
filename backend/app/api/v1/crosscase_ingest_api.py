from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.services.crosscase_ingest_runner import run_crosscase_ingestion

router = APIRouter(prefix="/api/v1/crosscase/ingest", tags=["Cross-Case Ingestion"])

@router.post("/")
def crosscase_ingest(payload: dict, db: Session = Depends(get_db)):
    case_ids = payload.get("case_ids")
    ufdr_ids = payload.get("ufdr_ids")

    result = run_crosscase_ingestion(db, case_ids, ufdr_ids)
    return result
