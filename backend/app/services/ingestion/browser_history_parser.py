import json
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp


def parse_browser_history_json(
    db: Session,
    file_bytes: bytes,
    filename: str,
    user_id: int,
    ufdr_id: int
):
    decrypted = decrypt_bytes(file_bytes)

    try:
        payload = json.loads(decrypted.decode("utf-8"))
    except Exception as e:
        print(f"[BROWSER] JSON decode failed: {e}")
        return

    # Payload may be dict or list
    rows = payload.get("data", []) if isinstance(payload, dict) else payload

    inserted = 0
    skipped = 0

    for row in rows:
        print(f"[DEBUG BROWSER ROW] {row}")

        if not isinstance(row, dict):
            skipped += 1
            continue

        url = row.get("url") or row.get("URL")
        domain = row.get("domain") or row.get("Domain")
        title = row.get("title") or row.get("Title")
        visit_time = row.get("visit_time") or row.get("VisitTime")
        browser = row.get("browser") or row.get("Browser")
        case_tag = row.get("case_tag") or row.get("CaseTag")

        if not url:
            skipped += 1
            continue

        entry = models.BrowserHistory(
            ufdr_id=ufdr_id,
            url=url,
            domain=domain,
            title=title,
            browser=browser,
            case_tag=case_tag,
            visit_time=normalize_timestamp(visit_time) if visit_time else None
        )

        db.add(entry)
        inserted += 1

    db.commit()
    print(f"[BROWSER_HISTORY] inserted: {inserted}, skipped: {skipped}")
