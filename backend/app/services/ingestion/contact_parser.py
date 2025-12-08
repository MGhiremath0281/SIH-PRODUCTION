import json, base64
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes


def parse_contacts_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):

    # Try decryption first
    try:
        decrypted = decrypt_bytes(file_bytes)
        raw = json.loads(decrypted.decode())
        is_binary = False
    except:
        decrypted = file_bytes
        raw = None
        is_binary = True

    # If not JSON → store whole file as binary UFDRIntel
    if is_binary:
        db.add(models.UFDRIntel(
            ufdr_id=ufdr_id,
            intel_type="RAW_BINARY",
            intel_key=filename,
            intel_value=base64.b64encode(decrypted).decode()
        ))
        db.commit()
        return

    # Normalize root: list or single object
    if isinstance(raw, dict):
        raw = [raw]

    for contact in raw:

        name = contact.get("name") or "Unknown"

        entries = contact.get("entries", [])

        facebook_id = None
        username = None
        profile_pictures = []

        # Extract info from entries
        for e in entries:
            category = (e.get("category") or "").lower()
            value = e.get("value")

            if not value:
                continue

            # --- Facebook ID ---
            if "facebook id" in category:
                facebook_id = value

            # --- Username ---
            if "username" in category:
                username = value

            # --- Profile picture URLs ---
            if "profile picture" in category:
                profile_pictures.append(value)

        # ================
        # Insert Contact
        # ================
        saved_contact = models.Contact(
            ufdr_id=ufdr_id,
            name=name,
            phone=None,
            email=None
        )
        db.add(saved_contact)
        db.flush()  # Get ID

        # ======================================
        # Save extra metadata into UFDRIntel
        # ======================================

        # Facebook ID
        if facebook_id:
            db.add(models.UFDRIntel(
                ufdr_id=ufdr_id,
                intel_type="CONTACT_FACEBOOK_ID",
                intel_key=name,
                intel_value=str(facebook_id)
            ))

        # Username
        if username:
            db.add(models.UFDRIntel(
                ufdr_id=ufdr_id,
                intel_type="CONTACT_USERNAME",
                intel_key=name,
                intel_value=str(username)
            ))

        # Profile pictures
        for pic in profile_pictures:
            db.add(models.UFDRIntel(
                ufdr_id=ufdr_id,
                intel_type="CONTACT_PHOTO",
                intel_key=name,
                intel_value=pic
            ))

    db.commit()

    print(f"[CONTACTS] inserted: {len(raw)}")
