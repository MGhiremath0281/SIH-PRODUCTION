import json
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp

# This function handles the ingestion of Download History data
def parse_downloads_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):
    decrypted = decrypt_bytes(file_bytes)

    try:
        payload = json.loads(decrypted.decode("utf-8"))
    except Exception as e:
        print(f"[DOWNLOADS] JSON decode failed: {e}")
        return

    rows = payload["data"] if isinstance(payload, dict) and "data" in payload else payload

    if not isinstance(rows, list):
        print("[DOWNLOADS] ERROR: rows is not a list")
        return

    inserted = 0
    skipped = 0

    for row in rows:
        if not isinstance(row, dict):
            skipped += 1
            continue

        fname = row.get("filename") or row.get("file_name")
        url = row.get("url")
        ts = row.get("timestamp") or row.get("download_time")
        ftype = row.get("file_type") or row.get("FileType")

        if not fname or not url:
            skipped += 1
            continue

        entry = models.DownloadHistory(
            ufdr_id=ufdr_id,
            file_name=fname,
            url=url,
            download_time=normalize_timestamp(ts) if ts else None,
            file_type=ftype
        )

        db.add(entry)
        inserted += 1

    db.commit()
    print(f"[DOWNLOADS] inserted: {inserted}, skipped: {skipped}")
