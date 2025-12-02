from sqlalchemy.orm import Session
from app.db.models import TextArtifact
from app.utils.embeddings import embed_text

def generate_embeddings_for_case(db: Session, case_id: int):
    artifacts = db.query(TextArtifact).filter(
        TextArtifact.case_id == case_id
    ).all()

    updated = 0

    for t in artifacts:
        text = t.text or ""

        # Skip empty texts
        if len(text.strip()) < 3:
            continue

        # Skip if embedding already valid
        if isinstance(t.embedding, list) and len(t.embedding) > 0:
            continue

        # Generate fresh embedding
        vector = embed_text(text)
        if vector:
            t.embedding = vector
            updated += 1

    db.commit()

    return {
        "case_id": case_id,
        "updated_embeddings": updated
    }
