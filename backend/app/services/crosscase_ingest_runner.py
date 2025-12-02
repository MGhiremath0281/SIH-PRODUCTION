from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import UFDRFile, ChatMessage, Contact, CallLog, BrowserHistory, UFDRIntel
from app.services.text_ingest_service import (
    ingest_chats, ingest_contacts, ingest_calls, ingest_browser, ingest_intel
)

def run_crosscase_ingestion(db: Session, case_ids: list[int] = None, ufdr_ids: list[int] = None):
    """
    Ingest all UFDR data into text_artifacts.
    """

    # Step 1 — select UFDRs
    q = db.query(UFDRFile)

    if ufdr_ids:
        q = q.filter(UFDRFile.id.in_(ufdr_ids))

    elif case_ids:
        q = q.filter(UFDRFile.case_id.in_(case_ids))

    ufdr_list = q.all()

    if not ufdr_list:
        return {"status": "no UFDR found", "count": 0}

    total_ingested = 0

    for ufdr in ufdr_list:
        print(f"📌 Processing UFDR: {ufdr.id} (Case {ufdr.case_id})")

        # 1. chats
        chats = db.query(ChatMessage).filter(ChatMessage.ufdr_id == ufdr.id).all()
        ingest_chats(db, ufdr.case_id, ufdr.id, chats)

        # 2. contacts
        contacts = db.query(Contact).filter(Contact.ufdr_id == ufdr.id).all()
        ingest_contacts(db, ufdr.case_id, ufdr.id, contacts)

        # 3. calls
        calls = db.query(CallLog).filter(CallLog.ufdr_id == ufdr.id).all()
        ingest_calls(db, ufdr.case_id, ufdr.id, calls)

        # 4. browser history
        browser = db.query(BrowserHistory).filter(BrowserHistory.ufdr_id == ufdr.id).all()
        ingest_browser(db, ufdr.case_id, ufdr.id, browser)

        # 5. intel
        intel = db.query(UFDRIntel).filter(UFDRIntel.ufdr_id == ufdr.id).all()
        ingest_intel(db, ufdr.case_id, ufdr.id, intel)

        total_ingested += 1
        print(f"✔ Completed UFDR {ufdr.id}")

    return {
        "status": "success",
        "ufdr_processed": total_ingested
    }
