from datetime import datetime
from app.db import models
from app.services.evidence.threat_keywords import THREAT_KEYWORDS


SEVERITY_ORDER = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]


def get_severity(category: str):
    """Normalize severity"""
    cat = category.upper().strip()
    return cat if cat in SEVERITY_ORDER else "LOW"


def save_evidence(db, ufdr_id, case_id, message_id, text):
    """Unified threat detection + severity + escalation"""

    if not text:
        return []

    lowered = text.lower()
    detected_items = []

    # Detect ALL matching keywords
    for category, keywords in THREAT_KEYWORDS.items():
        for word in keywords:
            if word in lowered:

                severity = get_severity(category)

                ev = models.EvidenceFlag(
                    ufdr_id=ufdr_id,
                    case_id=case_id,
                    message_id=message_id,
                    evidence_type=category,
                    threat_level=severity,
                    keyword=word,
                    content=text,
                    severity=severity,
                    detected_at=datetime.utcnow()
                )

                db.add(ev)
                db.flush()   # ensure IDs exist

                # Create live alert
                alert = models.LiveAlert(
                    case_id=case_id,
                    ufdr_id=ufdr_id,
                    alert_type=severity,
                    message=f"Threat detected: {word} ({severity})"
                )
                db.add(alert)

                # AUTO-ESCALATION RULE
                if severity in ["CRITICAL", "HIGH"]:
                    notif = models.Notification(
                        user_id=1,
                        title="🚨 High Risk Evidence Detected",
                        message=f"Evidence #{ev.id} flagged as {severity}"
                    )
                    db.add(notif)

                detected_items.append(ev)

    db.commit()
    return detected_items
