from app.db import models
from app.services.evidence.threat_keywords import THREAT_KEYWORDS


from app.db import models
from app.services.evidence.threat_keywords import THREAT_KEYWORDS
from datetime import datetime


def save_evidence(db, ufdr_id, case_id, message_id, text):
    if not text:
        return None

    lowered = text.lower()

    for category, keywords in THREAT_KEYWORDS.items():
        for word in keywords:
            if word in lowered:

                ev = models.EvidenceFlag(
                    ufdr_id=ufdr_id,
                    case_id=case_id,
                    message_id=message_id,
                    evidence_type=category,          # ✅ matches DB
                    threat_level=category.upper(),  # ✅ matches DB
                    keyword=word,
                    content=text,
                    severity="HIGH"
                )
                db.add(ev)
                db.flush()  # ensure ID is generated

                alert = models.LiveAlert(
                    case_id=case_id,
                    ufdr_id=ufdr_id,
                    alert_type=category,
                    message=f"Threat detected: {word}"
                )
                db.add(alert)

                return ev

    return None


