from sqlalchemy.orm import Session
from app.db import models

HIGH_RISK_WORDS = [
    "bomb", "kill", "attack", "rifle", "explosive",
    "sniper", "gun", "terror", "blast"
]


def evaluate_and_escalate(db: Session, evidence: models.Evidence):
    text = (evidence.content or "").lower()
    filename = (evidence.source_file or "").lower()

    risk = "low"

    for word in HIGH_RISK_WORDS:
        if word in text or word in filename:
            risk = "high"
            break

    # Save risk level
    evidence.risk_level = risk

    # Auto escalate
    if risk == "high" and evidence.escalated == 0:
        evidence.escalated = 1

        # Auto critical notification
        db.add(
            models.Notification(
                user_id=1,  # Admin user or control room
                title="🚨 HIGH RISK EVIDENCE DETECTED",
                message=f"Evidence #{evidence.id} flagged high risk"
            )
        )

    db.commit()
