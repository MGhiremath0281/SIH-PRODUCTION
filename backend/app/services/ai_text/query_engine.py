# backend/app/services/ai_text/query_engine.py

from typing import List, Dict, Any

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import models
from app.services.ai_text.entity_extractor import extract_entities

# Simple synonym / semantic expansion for investigation keywords
SEMANTIC_SYNONYMS: Dict[str, List[str]] = {
    "weapon": ["weapon", "gun", "pistol", "rifle", "ak47", "ak-47", "revolver"],
    "gun": ["gun", "pistol", "rifle", "weapon"],
    "crypto": ["crypto", "bitcoin", "btc", "wallet", "address", "wallet address"],
    "money": ["money", "cash", "payment", "transfer", "hawala"],
    "terror": ["terror", "attack", "bomb", "blast", "target", "explosive"],
}

ARMS_KEYWORDS = ["gun", "pistol", "rifle", "ak47", "ak-47", "weapon", "revolver"]
TERROR_KEYWORDS = ["bomb", "blast", "attack", "target", "explosive", "ied"]
FINANCIAL_KEYWORDS = ["crypto", "bitcoin", "btc", "wallet", "address", "payment", "hawala"]


def _expand_search_terms(raw_query: str) -> List[str]:
    """
    Expand the raw query with simple synonym mapping.
    E.g. "weapon" -> ["weapon", "gun", "pistol", "rifle", ...]
    """
    if not raw_query:
        return []

    raw_query_lower = raw_query.lower()
    tokens = [t.strip() for t in raw_query_lower.split() if t.strip()]

    expanded: List[str] = []
    for token in tokens:
        if token in SEMANTIC_SYNONYMS:
            expanded.extend(SEMANTIC_SYNONYMS[token])
        else:
            expanded.append(token)

    seen = set()
    final_terms: List[str] = []
    for term in expanded:
        if term not in seen:
            seen.add(term)
            final_terms.append(term)

    return final_terms


def _compute_risk_tags(text: str, entities: Dict[str, List[str]]) -> List[str]:
    """
    Very simple rule-based risk tagging:
    - financial_risk if crypto entities or financial words
    - arms_risk if arms-related keywords
    - terror_risk if bomb/attack/explosive words
    """
    risk_tags: List[str] = []
    text_lower = (text or "").lower()

    if entities.get("crypto") or any(w in text_lower for w in FINANCIAL_KEYWORDS):
        risk_tags.append("financial_risk")

    if any(w in text_lower for w in ARMS_KEYWORDS):
        risk_tags.append("arms_risk")

    if any(w in text_lower for w in TERROR_KEYWORDS):
        risk_tags.append("terror_risk")

    return risk_tags


def run_query(
    db: Session,
    query: str,
    ufdr_id: int | None = None,
    sender: str | None = None,
    limit: int = 100,
    allowed_ufdr_ids: list[int] | None = None,
) -> List[Dict[str, Any]]:
    """
    Phase 1, Version 3:
    - Simple LIKE-based search with semantic expansion.
    - Expands query terms with synonyms (weapon -> gun, pistol, etc.).
    - Filters by ufdr_id and sender when provided.
    - If allowed_ufdr_ids is provided (for IO RBAC), restricts to those UFDRs.
    - Adds entities and risk_tags to each result.
    """

    q = db.query(models.ChatMessage)

    # RBAC: if we got a list of allowed_ufdr_ids (for IO), use it
    if allowed_ufdr_ids is not None:
        if not allowed_ufdr_ids:
            # IO has no UFDRs → no results
            return []
        q = q.filter(models.ChatMessage.ufdr_id.in_(allowed_ufdr_ids))
    elif ufdr_id is not None:
        # Normal case: specific UFDR requested
        q = q.filter(models.ChatMessage.ufdr_id == ufdr_id)

    if sender:
        q = q.filter(models.ChatMessage.sender == sender)

    # Semantic-ish search with synonym expansion
    if query:
        terms = _expand_search_terms(query)
        if terms:
            or_clauses = [
                models.ChatMessage.text.ilike(f"%{term}%")
                for term in terms
            ]
            q = q.filter(or_(*or_clauses))

    q = q.order_by(models.ChatMessage.timestamp.desc()).limit(limit)

    results: List[Dict[str, Any]] = []
    for m in q.all():
        entities = extract_entities(m.text or "")
        risk_tags = _compute_risk_tags(m.text or "", entities)

        results.append(
            {
                "id": m.id,
                "type": "chat",
                "text": m.text or "",
                "timestamp": m.timestamp.isoformat() if m.timestamp else None,
                "entities": entities,
                "risk_tags": risk_tags,
            }
        )

    return results
