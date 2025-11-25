from sqlalchemy.orm import Session
from sqlalchemy import select, or_
from app.db import models
from app.services.query.nl_parser import detect_target, extract_keywords


# -----------------------------
# Helper: Generate OR conditions
# -----------------------------
def any_like(column, patterns):
    return or_(*[column.ilike(p) for p in patterns])


# -----------------------------
# Main NL Query Engine
# -----------------------------
def run_nl_query(db: Session, case_id: int, query: str):
    query_lower = query.lower()

    # Step 1: Extract query meaning
    target = detect_target(query)
    keywords = extract_keywords(query)

    # Step 2: Weapon enrichment
    weapon_words = [
        "gun", "knife", "pistol", "rifle",
        "bomb", "explosive", "katta",
        "weapon", "firearm", "revolver", "shotgun"
    ]

    if any(w in query_lower for w in ["weapon", "gun", "knife", "bomb"]):
        keywords += weapon_words

    patterns = [f"%{k}%" for k in keywords]

    # Step 3: Get UFDR IDs
    ufdr_ids = select(models.UFDRFile.id).where(
        models.UFDRFile.case_id == case_id
    )

    results = {
        "case_id": case_id,
        "query": query,
        "detected_target": target,
        "keywords": keywords,
        "total_results": 0,
        "data": {}
    }

    # -----------------------------
    # CHATS
    # -----------------------------
    if target in (None, "chat"):
        q = db.query(models.ChatMessage).filter(
            models.ChatMessage.ufdr_id.in_(ufdr_ids)
        )

        if patterns:
            q = q.filter(any_like(models.ChatMessage.text, patterns))

        chats = q.all()
        results["data"]["chats"] = [{
            "sender": c.sender,
            "receiver": c.receiver,
            "text": c.text,
            "timestamp": c.timestamp,
            "platform": c.platform
        } for c in chats]

    # -----------------------------
    # CALLS
    # -----------------------------
    if target in (None, "call"):
        q = db.query(models.CallLog).filter(
            models.CallLog.ufdr_id.in_(ufdr_ids)
        )

        if patterns:
            q = q.filter(
                any_like(models.CallLog.caller, patterns) |
                any_like(models.CallLog.callee, patterns) |
                any_like(models.CallLog.call_type, patterns)
            )

        calls = q.all()
        results["data"]["calls"] = [{
            "caller": c.caller,
            "callee": c.callee,
            "type": c.call_type,
            "timestamp": c.timestamp
        } for c in calls]

    # -----------------------------
    # MEDIA
    # -----------------------------
    if target in (None, "media"):
        q = db.query(models.MediaFile).filter(
            models.MediaFile.ufdr_id.in_(ufdr_ids)
        )

        if patterns:
            q = q.filter(any_like(models.MediaFile.file_path, patterns))

        media = q.all()
        results["data"]["media"] = [{
            "file_path": m.file_path,
            "type": m.file_type,
            "created_at": m.created_at
        } for m in media]

    # -----------------------------
    # CONTACTS
    # -----------------------------
    if target in (None, "contact"):
        q = db.query(models.Contact).filter(
            models.Contact.ufdr_id.in_(ufdr_ids)
        )

        if patterns:
            q = q.filter(
                any_like(models.Contact.name, patterns) |
                any_like(models.Contact.phone, patterns)
            )

        contacts = q.all()
        results["data"]["contacts"] = [{
            "name": c.name,
            "phone": c.phone
        } for c in contacts]

    # -----------------------------
    # EVIDENCE (REAL TABLE FIXED)
    # -----------------------------
     # -----------------------------
# Search EVIDENCE FLAGS
# -----------------------------
    if target in (None, "evidence"):
         q = db.query(models.EvidenceFlag).filter(
        models.EvidenceFlag.case_id == case_id
    )

    if patterns:
        # ✅ safely check existing columns
        conds = []
        if hasattr(models.EvidenceFlag, "content"):
            conds.append(any_like(models.EvidenceFlag.content, patterns))
        if hasattr(models.EvidenceFlag, "context"):
            conds.append(any_like(models.EvidenceFlag.context, patterns))
        if hasattr(models.EvidenceFlag, "keyword"):
            conds.append(any_like(models.EvidenceFlag.keyword, patterns))

        if conds:
            from sqlalchemy import or_
            q = q.filter(or_(*conds))

    evidence = q.all()

    results["data"]["evidence"] = [
        {
            "type": e.evidence_type,
            "threat": e.threat_level,
            "keyword": e.keyword,
            "text": e.content or e.context,
            "severity": e.severity,
            "created_at": e.detected_at
        } for e in evidence
    ]


    # ✅ Always return a valid response
    total = sum(len(v) for v in results["data"].values())
    results["total_results"] = total

    if total == 0:
        results["message"] = "No matching data found in this case."

    return results
