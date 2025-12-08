import json, base64
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp


def parse_chats_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):

    # Try JSON decrypt
    try:
        decrypted = decrypt_bytes(file_bytes)
        json_text = decrypted.decode("utf-8", errors="ignore")
        payload = json.loads(json_text)
        is_binary = False
    except:
        # Store raw if not JSON
        db.add(models.UFDRIntel(
            ufdr_id=ufdr_id,
            intel_type="RAW_BINARY_CHAT",
            intel_key=filename,
            intel_value=base64.b64encode(file_bytes).decode()
        ))
        db.commit()
        return

    # Normalize threads
    threads = payload if isinstance(payload, list) else [payload]

    total_inserted = 0

    for thread in threads:

        platform = thread.get("source") or "Messenger"
        participants = thread.get("participants", [])

        # id → name map
        name_map = {str(p.get("id")): p.get("name") for p in participants}

        # Messages list
        messages = thread.get("messages", [])

        for msg in messages:

            sender_id = str(msg.get("sender_id"))
            sender_name = msg.get("sender_name") or name_map.get(sender_id, "Unknown")

            # Receiver = any participant except sender
            receiver_name = None
            for p in participants:
                if str(p.get("id")) != sender_id:
                    receiver_name = p.get("name")
                    break

            chat = models.ChatMessage(
                ufdr_id=ufdr_id,
                sender=str(sender_name),
                receiver=str(receiver_name) if receiver_name else None,
                timestamp=normalize_timestamp(msg.get("timestamp")),
                text=msg.get("body"),
                platform=str(platform)
            )

            db.add(chat)
            total_inserted += 1

            # Attachments
            for att in msg.get("attachments", []):
                db.add(models.UFDRIntel(
                    ufdr_id=ufdr_id,
                    intel_type="CHAT_ATTACHMENT",
                    intel_key=att.get("filename") or "attachment",
                    intel_value=att.get("url") or "",
                    extra_info=att.get("content_type") or ""
                ))

    db.commit()
    print(f"[CHAT] inserted: {total_inserted}")
