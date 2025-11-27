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
    - Base64 encoded AES-GCM
    """

    if not enc_data:
        raise ValueError("Empty encrypted payload")

    enc_data = enc_data.strip()

    # ✅ Plain JSON passthrough
    if enc_data.startswith(b"{") or enc_data.startswith(b"["):
        return enc_data

    # ✅ Try Base64 decode safely
    try:
        if b":" not in enc_data:
            raw = base64.b64decode(enc_data, validate=True)
        else:
            raw = enc_data
    except Exception:
        raw = enc_data

    # ✅ STRICT LENGTH CHECK
    if len(raw) < 28:
        raise ValueError(f"Encrypted payload too short: {len(raw)} bytes")

    nonce = raw[:12]
    ciphertext_and_tag = raw[12:]

    try:
        aesgcm = AESGCM(AES_KEY)
        plaintext = aesgcm.decrypt(nonce, ciphertext_and_tag, None)
        return plaintext
    except Exception as e:
        raise ValueError(f"Decryption failed: {str(e)}")
