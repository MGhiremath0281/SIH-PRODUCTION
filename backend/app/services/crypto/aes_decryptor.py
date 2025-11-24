import os
import base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


RAW_KEY = os.getenv("UFDR_AES_KEY")
if not RAW_KEY:
    raise RuntimeError("UFDR_AES_KEY not set in environment")

try:
    AES_KEY = base64.b64decode(RAW_KEY)
except Exception:
    raise RuntimeError("UFDR_AES_KEY is not valid base64")

if len(AES_KEY) != 32:
    raise RuntimeError("AES key must be 32 bytes (AES-256)")

def decrypt_bytes(enc_data: bytes) -> bytes:
    """
    Supports:
    - Plain JSON
    - AES-GCM encrypted bytes (nonce + ciphertext+tag)
    - Base64 encoded version of the same
    """

    enc_data = enc_data.strip()

    # 1) Plain JSON → return
    if enc_data.startswith(b"{") or enc_data.startswith(b"["):
        return enc_data

    # 2) Try base64 decode
    try:
        if b":" not in enc_data:
            raw = base64.b64decode(enc_data)
        else:
            raw = enc_data
    except Exception:
        raw = enc_data

    # 3) Must be AES-GCM
    if len(raw) < 13:
        raise ValueError("Encrypted payload too short")

    nonce = raw[:12]
    ciphertext_and_tag = raw[12:]

    try:
        aesgcm = AESGCM(AES_KEY)
        plaintext = aesgcm.decrypt(nonce, ciphertext_and_tag, None)
        return plaintext
    except Exception as e:
        raise ValueError(f"Decryption failed: {str(e)}")
