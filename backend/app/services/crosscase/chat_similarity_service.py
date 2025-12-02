from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from app.db.models import TextArtifact


def compute_chat_similarity(db, case_ids, top_n=50):
    case1, case2 = case_ids

    # Get text artifacts for each case
    texts1 = [
        t.text.strip() for t in db.query(TextArtifact)
        .filter(TextArtifact.case_id == case1)
        .filter(TextArtifact.artifact_type == "chat")
        .filter(TextArtifact.text != "")
    ]

    texts2 = [
        t.text.strip() for t in db.query(TextArtifact)
        .filter(TextArtifact.case_id == case2)
        .filter(TextArtifact.artifact_type == "chat")
        .filter(TextArtifact.text != "")
    ]

    # No data?
    if not texts1 or not texts2:
        return {"pairs": []}

    # Combine vocabulary
    vectorizer = TfidfVectorizer().fit(texts1 + texts2)

    tfidf1 = vectorizer.transform(texts1)
    tfidf2 = vectorizer.transform(texts2)

    # Compute cross-case similarity matrix
    sim_matrix = cosine_similarity(tfidf1, tfidf2)

    results = []

    for i, t1 in enumerate(texts1):
        for j, t2 in enumerate(texts2):
            sim = sim_matrix[i][j]
            if sim > 0.80:   # threshold
                results.append({
                    "text1": t1,
                    "text2": t2,
                    "similarity": float(sim)
                })

    # Sort by similarity descending
    results.sort(key=lambda x: -x["similarity"])

    # Limit output
    return {"pairs": results[:top_n]}

def compute_chat_similarity_score(db, case_ids):
    """
    Returns a single chat similarity score between two cases.
    We will average the top-N most similar messages.
    """

    case1, case2 = case_ids

    # Load text artifacts for both cases
    texts_case1 = [
        t.text.strip() for t in db.query(TextArtifact)
        .filter(TextArtifact.case_id == case1, TextArtifact.text != None)
    ]

    texts_case2 = [
        t.text.strip() for t in db.query(TextArtifact)
        .filter(TextArtifact.case_id == case2, TextArtifact.text != None)
    ]

    if not texts_case1 or not texts_case2:
        return 0.0

    # Compute pairwise embeddings using TF-IDF
    vectorizer = TfidfVectorizer(stop_words="english")
    all_texts = texts_case1 + texts_case2
    tfidf = vectorizer.fit_transform(all_texts)

    n1 = len(texts_case1)
    tfidf_case1 = tfidf[:n1]
    tfidf_case2 = tfidf[n1:]

    # Compute cosine similarity matrix
    similarity_matrix = cosine_similarity(tfidf_case1, tfidf_case2)

    # Extract top N highest scores (N=20)
    flat_scores = similarity_matrix.flatten()
    flat_scores.sort()

    top_n = flat_scores[-20:] if len(flat_scores) >= 20 else flat_scores

    return float(sum(top_n) / len(top_n))
