import json, base64
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes


def parse_contacts_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):

    # Try decrypt → JSON
    try:
        decrypted = decrypt_bytes(file_bytes)
        raw = json.loads(decrypted.decode())
        is_binary = False
    except:
        decrypted = file_bytes
        raw = None
        is_binary = True

    # If not JSON, store the file raw
    if is_binary:
        db.add(models.UFDRIntel(
            ufdr_id=ufdr_id,
            intel_type="RAW_BINARY",
            intel_key=filename,
            intel_value=base64.b64encode(decrypted).decode()
        ))
        db.commit()
        return

    # Contacts JSON can be list or single object
    if isinstance(raw, dict):
        raw = [raw]

    for contact in raw:

        name = contact.get("name")
        entries = contact.get("entries", [])

        facebook_id = None
        profile_pictures = []

        # Extract values
        for e in entries:
            category = e.get("category", "")
            value = e.get("value")

            # Facebook ID
            if "facebook id" in category.lower():
                facebook_id = value

            # profile pictures
            if "profile picture" in category.lower() and value:
                profile_pictures.append(value)

        # Insert into Contact table
        saved_contact = models.Contact(
            ufdr_id=ufdr_id,
            name=name,
            phone=None,
            email=None,
            identifier=facebook_id   # OPTIONAL: Add this to your model
        )
        db.add(saved_contact)
        db.flush()  # get contact ID

        # Save profile pictures into UFDRIntel
        for pic in profile_pictures:
            db.add(models.UFDRIntel(
                ufdr_id=ufdr_id,
                intel_type="CONTACT_PHOTO",
                intel_key=name,
                intel_value=pic
            ))

    db.commit()
