import json, base64
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp


def parse_chats_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):

    # Try decryption first
    try:
        decrypted = decrypt_bytes(file_bytes)
        raw = json.loads(decrypted.decode())
        is_binary = False
    except:
        # If not JSON, store as raw binary
        decrypted = file_bytes
        raw = None
        is_binary = True

    if is_binary:
        db.add(models.UFDRIntel(
            ufdr_id=ufdr_id,
            intel_type="RAW_BINARY",
            intel_key=filename,
            intel_value=base64.b64encode(decrypted).decode()
        ))
        db.commit()
        return

    # Messenger exports can be a single JSON object
    if isinstance(raw, dict):
        raw = [raw]

    for thread in raw:

        # Messenger thread-level fields
        platform = thread.get("source", "Messenger")
        participants = thread.get("participants", [])

        # Build helper: user_id → name
        participant_map = {p.get("id"): p.get("name") for p in participants}

        # MESSAGE LIST
        messages = thread.get("messages", [])

        for msg in messages:

            sender_id = msg.get("sender_id")
            sender_name = msg.get("sender_name") or participant_map.get(sender_id)

            # Receiver = any participant except sender
            receiver_name = None
            for p in participants:
                if p.get("id") != sender_id:
                    receiver_name = p.get("name")
                    break

            text = msg.get("body")

            # Insert message record
            chat = models.ChatMessage(
                ufdr_id=ufdr_id,
                sender=sender_name,
                receiver=receiver_name,
                timestamp=normalize_timestamp(msg.get("timestamp")),
                text=text,
                platform=platform
            )

            db.add(chat)

            # ============================
            #   HANDLE ATTACHMENTS
            # ============================
            attachments = msg.get("attachments", [])
            for att in attachments:

                filename = att.get("filename") or "attachment"
                url = att.get("url")
                content_type = att.get("content_type")

                db.add(models.UFDRIntel(
                    ufdr_id=ufdr_id,
                    intel_type="CHAT_ATTACHMENT",
                    intel_key=filename,
                    intel_value=url or "",
                    extra_info=content_type
                ))

    db.commit()
