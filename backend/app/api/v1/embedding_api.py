from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.services.embedding_service import generate_embeddings_for_case

router = APIRouter(prefix="/api/v1/crosscase", tags=["CrossCase"])

@router.post("/generate-embeddings")
def generate_embeddings(case_id: int, db: Session = Depends(get_db)):
    return generate_embeddings_for_case(db, case_id)
