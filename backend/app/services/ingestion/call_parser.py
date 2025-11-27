import json
from sqlalchemy.orm import Session

from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp
from app.services.evidence.evidence_engine import save_evidence
from app.services.evidence.escalation_engine import evaluate_and_escalate


def parse_calls_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):

    # 🔥 HARD DEBUG
    print(f"[DEBUG] {filename} raw size: {len(file_bytes)} bytes")

    if len(file_bytes) < 28:
        raise ValueError(f"{filename} is too small to be valid encrypted AES-GCM")

    # ✅ DO NOT REMOVE THIS (uses your AES key from env)
    decrypted = decrypt_bytes(file_bytes)

    try:
        raw = json.loads(decrypted.decode("utf-8"))
    except Exception as e:
        raise ValueError(f"Invalid JSON after decryption: {str(e)}")

    ufdr = db.query(models.UFDRFile).filter(models.UFDRFile.id == ufdr_id).first()
    case_id = ufdr.case_id if ufdr else None

    imported_count = 0

    for row in raw:
        source = (row.get("source") or "").lower()
        data = row.get("data", {})

        if not isinstance(data, dict):
            continue

        # ✅ Allow multiple key variants
        caller = data.get("Caller") or data.get("caller") or data.get("CallerNumber")
        callee = data.get("Callee") or data.get("callee") or data.get("Receiver") or data.get("ReceiverNumber")

        timestamp = data.get("Timestamp") or data.get("timestamp")
        duration = data.get("Duration") or data.get("duration") or 0
        call_type = data.get("Type") or data.get("type")

        if not caller or not callee:
            continue

        call = models.CallLog(
            ufdr_id=ufdr_id,
            caller=caller,
            callee=callee,
            timestamp=normalize_timestamp(timestamp),
            duration_seconds=int(duration),
            call_type=call_type
        )

        db.add(call)
        db.flush()
        imported_count += 1

        # ✅ Evidence
        if case_id:
            threat_text = f"CallType={call.call_type}, Caller={call.caller}, Callee={call.callee}"
            evidence = save_evidence(
                db=db,
                ufdr_id=ufdr_id,
                case_id=case_id,
                message_id=None,
                text=threat_text
            )
            if evidence:
                evaluate_and_escalate(db, evidence)

    if imported_count == 0:
        raise ValueError("No valid calls found in decrypted payload")

    db.commit()
