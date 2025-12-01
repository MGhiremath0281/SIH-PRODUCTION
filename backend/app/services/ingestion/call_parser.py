import json
from sqlalchemy.orm import Session

from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp


def parse_calls_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):

    print(f"[DEBUG] ===== {filename} =====")
    print(f"[DEBUG] Raw bytes: {len(file_bytes)}")

    decrypted = decrypt_bytes(file_bytes)
    print(f"[DEBUG] Decrypted size: {len(decrypted)}")
    print(f"[DEBUG] First 300 chars:\n{decrypted[:300].decode(errors='ignore')}")

    # Load decrypted JSON safely
    try:
        payload = json.loads(decrypted.decode("utf-8"))
    except Exception as e:
        print(f"[CALLS] JSON decode failed: {e}")
        return

    # Accept either {"data":[...]} OR plain [...]
    rows = payload["data"] if isinstance(payload, dict) and "data" in payload else payload

    if not isinstance(rows, list):
        print("[CALLS] ERROR: rows is not a list")
        return

    imported_count = 0

    for row in rows:

        # UFDR XML export uses wrapper: {"source": ..., "data": {...}}
        if isinstance(row, dict) and "data" in row and isinstance(row["data"], dict):
            data = row["data"]
        else:
            data = row

        if not isinstance(data, dict):
            continue

        # ===========================
        # Field Extraction (Flexible)
        # ===========================
        caller = (
            data.get("CallerNumber")
            or data.get("Caller")
            or "Unknown"
        )

        callee = (
            data.get("ReceiverNumber")
            or data.get("Callee")
            or "Unknown"
        )

        call_type = (
            data.get("CallType")
            or data.get("Type")
            or data.get("type")
            or "Unknown"
        )

        timestamp = (
            data.get("CallTimestamp")
            or data.get("Timestamp")
            or None
        )

        duration = (
            data.get("CallDuration")
            or data.get("Duration")
            or 0
        )

        # ===========================
        # Create CallLog entry
        # ===========================
        call = models.CallLog(
            ufdr_id=ufdr_id,
            caller=str(caller),
            callee=str(callee),
            timestamp=normalize_timestamp(timestamp) if timestamp else None,
            duration_seconds=int(duration),
            call_type=str(call_type)
        )

        db.add(call)
        imported_count += 1

    # ===========================
    # Save Results
    # ===========================
    if imported_count == 0:
        print("[CALLS] ERROR: No valid calls parsed")
        return

    db.commit()
    print(f"[CALLS] inserted: {imported_count}")
