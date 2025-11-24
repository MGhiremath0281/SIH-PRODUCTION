from app.db import models
from app.services.evidence.threat_keywords import THREAT_KEYWORDS


def save_evidence(db, ufdr_id, case_id, message_id, text):
    if not text:
        return

    lowered = text.lower()

    for category, keywords in THREAT_KEYWORDS.items():
        for word in keywords:
            if word in lowered:

                # ✅ Evidence
                ev = models.EvidenceFlag(
                    ufdr_id=ufdr_id,
                    case_id=case_id,
                    message_id=message_id,
                    threat_type=category,
                    raw_text=text
                )
                db.add(ev)

                # ✅ Live Alert
                alert = models.LiveAlert(
                    case_id=case_id,
                    ufdr_id=ufdr_id,
                    alert_type=category,
                    message=f"Threat detected: {word}"
                )
                db.add(alert)

                return  # Stop after first match
