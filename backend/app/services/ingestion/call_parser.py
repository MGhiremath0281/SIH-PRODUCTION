import json
from sqlalchemy.orm import Session

from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp
from app.services.evidence.evidence_engine import save_evidence
from app.services.evidence.escalation_engine import evaluate_and_escalate


def parse_calls_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):

    print(f"[DEBUG] ===== {filename} =====")
    print(f"[DEBUG] Raw bytes: {len(file_bytes)}")

    decrypted = decrypt_bytes(file_bytes)

    print(f"[DEBUG] Decrypted size: {len(decrypted)}")
    print(f"[DEBUG] First 300 chars:\n{decrypted[:300].decode(errors='ignore')}")

    raw = json.loads(decrypted.decode("utf-8"))

    ufdr = db.query(models.UFDRFile).filter(models.UFDRFile.id == ufdr_id).first()
    case_id = ufdr.case_id if ufdr else None

    imported_count = 0

    for row in raw:
        data = row.get("data", {})

        caller = data.get("CallerNumber") or data.get("Caller")
        callee = data.get("ReceiverNumber") or data.get("Callee")

        call_type = data.get("CallType") or data.get("Type")

        timestamp = (
            data.get("CallTimestamp")
            or data.get("Timestamp")
        )

        duration = (
            data.get("CallDuration")
            or data.get("Duration")
            or 0
        )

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
            threat_text = f"{call.call_type} | {call.caller} -> {call.callee}"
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
        raise ValueError("No valid calls parsed")

    db.commit()
