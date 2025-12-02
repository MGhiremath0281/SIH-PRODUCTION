from app.db.models import (
    TextArtifact,
    ChatMessage,
    Contact,
    BrowserHistory,
    CallLog,
    UFDRIntel,
)
from app.services.utils_extract import (
    extract_phones, extract_emails, extract_urls, extract_names_for_contact
)
from sqlalchemy.orm import Session


def safe_text(val):
    if not val:
        return None
    val = str(val).strip()
    if val == "" or len(val) < 2:
        return None
    return val


def ingest_chats(db: Session, case_id, ufdr_id, rows):
    """
    Ingests chat messages into the TextArtifact table.
    """
    for c in rows:
        text = safe_text(c.text)
        if not text:
            continue  # skip empty chats

        ta = TextArtifact(
            case_id=case_id,
            ufdr_id=ufdr_id,
            artifact_type="chat",
            artifact_id=c.id,
            text=text,
            phone_numbers=extract_phones(text),
            emails=extract_emails(text),
            urls=extract_urls(text),
            names=[]
        )
        db.add(ta)
    db.commit()


def ingest_contacts(db: Session, case_id, ufdr_id, rows):
    """
    Ingests contact information (name, phone, email) into TextArtifact table.
    """
    for c in rows:
        # Concatenate contact details for comprehensive extraction
        text = safe_text(f"{c.name or ''} {c.phone or ''} {c.email or ''}")
        if not text:
            continue  # skip empty contacts

        ta = TextArtifact(
            case_id=case_id,
            ufdr_id=ufdr_id,
            artifact_type="contact",
            artifact_id=c.id,
            text=text,
            # Extract relevant entities from the combined text
            phone_numbers=extract_phones(text),
            emails=extract_emails(text),
            urls=extract_urls(text),
            # Use the dedicated contact name extractor
            names=extract_names_for_contact(c.name)
        )
        db.add(ta)
    db.commit()

def ingest_browser(db: Session, case_id, ufdr_id, rows):
    """
    Ingests browser history (title, URL, domain) into TextArtifact table.
    """
    for b in rows:
        # Concatenate browser data
        text = safe_text(f"{b.title or ''} {b.url or ''} {b.domain or ''}")
        if not text:
            continue  # skip blank browser rows

        ta = TextArtifact(
            case_id=case_id,
            ufdr_id=ufdr_id,
            artifact_type="browser",
            artifact_id=b.id,
            text=text,
            # Extract relevant entities from the combined text
            phone_numbers=extract_phones(text),
            emails=extract_emails(text),
            urls=extract_urls(text),
            names=[] # Names are less relevant for browser history
        )
        db.add(ta)
    db.commit()


def ingest_calls(db: Session, case_id, ufdr_id, rows):
    """
    Ingests call log details (caller, callee, type) into TextArtifact table.
    """
    for c in rows:
        # Concatenate call details
        text = safe_text(f"{c.caller or ''} {c.callee or ''} {c.call_type or ''}")
        if not text:
            continue  # skip empty call logs

        ta = TextArtifact(
            case_id=case_id,
            ufdr_id=ufdr_id,
            artifact_type="call",
            artifact_id=c.id,
            text=text,
            # Extract relevant entities from the combined text
            phone_numbers=extract_phones(text),
            emails=extract_emails(text),
            urls=extract_urls(text),
            names=[] # Names are less relevant for call logs
        )
        db.add(ta)
    db.commit()

def ingest_intel(db: Session, case_id, ufdr_id, rows):
    """
    Ingests UFDR Intel (key and value) into TextArtifact table.
    """
    for r in rows:
        # Concatenate Intel key and value
        text = safe_text(f"{r.intel_key or ''} {r.intel_value or ''}")
        if not text:
            continue  # skip blank intel rows

        ta = TextArtifact(
            case_id=case_id,
            ufdr_id=ufdr_id,
            artifact_type="intel",
            artifact_id=r.id,
            text=text,
            # Extract relevant entities from the combined text
            phone_numbers=extract_phones(text),
            emails=extract_emails(text),
            urls=extract_urls(text),
            names=[] # Names are less relevant for generic intel
        )
        db.add(ta)
    db.commit()