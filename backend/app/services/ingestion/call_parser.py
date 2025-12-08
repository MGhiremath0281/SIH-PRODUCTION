import json
from sqlalchemy.orm import Session
from urllib.parse import urlparse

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

        # Flatten wrapped structure
        data = row["data"] if isinstance(row, dict) and "data" in row else row
        if not isinstance(data, dict):
            continue

        # ===========================
        #      EXTRACT FIELDS
        # ===========================

        timestamp = data.get("timestamp")
        source = data.get("source")  # Facebook Messenger
        direction = data.get("direction")  # Incoming / Outgoing
        duration_raw = data.get("duration")  # "00:01:17"
        parties = data.get("parties", [])

        # Convert duration HH:MM:SS → seconds
        duration_seconds = 0
        if isinstance(duration_raw, str) and ":" in duration_raw:
            try:
                h, m, s = duration_raw.split(":")
                duration_seconds = int(h) * 3600 + int(m) * 60 + int(float(s))
            except:
                duration_seconds = 0

        # ===========================
        #   DETECT CALLER & CALLEE
        # ===========================

        caller = "Unknown"
        callee = "Unknown"

        # Logic:
        # Incoming  -> caller is "From", callee is "To"
        # Outgoing  -> caller is "From" (owner), callee is "To"
        from_party = None
        to_party = None

        for p in parties:
            role = str(p.get("role", "")).lower()
            if role == "from":
                from_party = p.get("name") or p.get("id")
            if role == "to":
                to_party = p.get("name") or p.get("id")

        if direction and direction.lower() == "incoming":
            caller = from_party or "Unknown"
            callee = to_party or "Unknown"

        elif direction and direction.lower() == "outgoing":
            caller = from_party or "Unknown"
            callee = to_party or "Unknown"

        else:
            # fallback
            caller = from_party or "Unknown"
            callee = to_party or "Unknown"

        # ===========================
        #   BUILD DB ENTRY
        # ===========================

        call = models.CallLog(
            ufdr_id=ufdr_id,
            caller=str(caller),
            callee=str(callee),
            timestamp=normalize_timestamp(timestamp) if timestamp else None,
            duration_seconds=duration_seconds,
            call_type=direction or "Unknown",
            source=source or "Unknown"
        )

        db.add(call)
        imported_count += 1

    # ===========================
    # SAVE RESULTS
    # ===========================
    if imported_count == 0:
        print("[CALLS] ERROR: No valid calls parsed")
        return

    db.commit()
    print(f"[CALLS] inserted: {imported_count}")
