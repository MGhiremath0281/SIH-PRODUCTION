import json
from app.services.crypto.aes_decryptor import decrypt_bytes


def load_json_safely(file_bytes: bytes, filename: str):
    print(f"\n[DEBUG] ===== {filename} =====")

    # Step 1: Raw size
    print(f"[DEBUG] Raw bytes: {len(file_bytes)}")

    # Step 2: Try decrypt
    try:
        decrypted = decrypt_bytes(file_bytes)
        print(f"[DEBUG] Decrypted size: {len(decrypted)}")
    except Exception as e:
        print(f"[ERROR] Decryption failed: {str(e)}")
        raise

    # Step 3: Try JSON parse
    try:
        text = decrypted.decode("utf-8", errors="replace")
        print(f"[DEBUG] First 300 chars:\n{text[:300]}")
        return json.loads(text)
    except Exception as e:
        print(f"[ERROR] JSON parse failed: {str(e)}")
        raise
