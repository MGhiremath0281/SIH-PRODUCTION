import numpy as np
from sqlalchemy.orm import Session
from app.db.models import TextArtifact


def cosine(a, b):
    if a is None or b is None:
        return 0.0
    if np.linalg.norm(a) == 0 or np.linalg.norm(b) == 0:
        return 0.0
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def get_case_embedding(db: Session, case_id: int):
    # 1️⃣ Fetch only rows with NON-NULL embeddings
    artifacts = db.query(TextArtifact).filter(
        TextArtifact.case_id == case_id,
        TextArtifact.embedding.isnot(None)
    ).all()

    if not artifacts:
        return None

    vectors = []

    for a in artifacts:
        emb = a.embedding

        # 2️⃣ Handle JSONB list -> python list
        if isinstance(emb, list):
            vec = np.array(emb, dtype=float)
        else:
            # JSONB comes as dict or string sometimes.
            try:
                vec = np.array(list(emb), dtype=float)
            except:
                continue     # skip invalid embeddings

        # 3️⃣ Validate numeric vector
        if vec.size == 0:
            continue

        vectors.append(vec)

    if not vectors:
        return None

    # 4️⃣ Return mean vector
    return np.mean(vectors, axis=0)


def compute_case_similarity(db: Session, case_ids: list[int]):
    if len(case_ids) != 2:
        return {"error": "Exactly two case_ids required"}

    c1, c2 = case_ids

    # Get embeddings
    emb1 = get_case_embedding(db, c1)
    emb2 = get_case_embedding(db, c2)

    embedding_similarity = cosine(emb1, emb2)

    # entity overlap via phone numbers
    phones_case1 = set()
    phones_case2 = set()

    case1_artifacts = db.query(TextArtifact).filter(TextArtifact.case_id == c1).all()
    case2_artifacts = db.query(TextArtifact).filter(TextArtifact.case_id == c2).all()

    for t in case1_artifacts:
        phones_case1.update(t.phone_numbers or [])

    for t in case2_artifacts:
        phones_case2.update(t.phone_numbers or [])

    if phones_case1 or phones_case2:
        entity_similarity = len(phones_case1 & phones_case2) / max(len(phones_case1), 1)
    else:
        entity_similarity = 0

    # chat similarity
    from app.services.crosscase.chat_similarity_service import compute_chat_similarity_score
    chat_similarity = compute_chat_similarity_score(db, case_ids)

    # final weighting
    final_score = (
        embedding_similarity * 0.6 +
        entity_similarity * 0.2 +
        chat_similarity * 0.2
    )

    return {
        "case_ids": case_ids,
        "embedding_similarity": round(embedding_similarity, 5),
        "entity_similarity": round(entity_similarity, 5),
        "chat_similarity": round(chat_similarity, 5),
        "final_similarity_score": round(final_score, 5)
    }
