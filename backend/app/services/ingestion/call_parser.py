import json
from sqlalchemy.orm import Session

from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp
from app.services.evidence.evidence_engine import save_evidence
from app.services.evidence.escalation_engine import evaluate_and_escalate


def parse_calls_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):
    decrypted = decrypt_bytes(file_bytes)
    raw = json.loads(decrypted.decode("utf-8"))

    ufdr = db.query(models.UFDRFile).filter(models.UFDRFile.id == ufdr_id).first()
    case_id = ufdr.case_id if ufdr else None

    for row in raw:
        if row.get("source") != "call_logs.xml":
            continue

        data = row.get("data", {})

        call = models.CallLog(
            ufdr_id=ufdr_id,
            caller=data.get("Caller"),
            callee=data.get("Callee"),
            timestamp=normalize_timestamp(data.get("Timestamp")),
            duration_seconds=int(data.get("Duration") or 0),
            call_type=data.get("Type"),
        )

        db.add(call)
        db.flush()

        # Threat detection
        if case_id:
            threat_text = f"CallType={call.call_type}, Caller={call.caller}, Callee={call.callee}"

            evidence = save_evidence(
                db=db,
                ufdr_id=ufdr_id,
                case_id=case_id,
                message_id=None,
                text=threat_text.strip()
            )
            if evidence:
                evaluate_and_escalate(db, evidence)

    db.commit()
