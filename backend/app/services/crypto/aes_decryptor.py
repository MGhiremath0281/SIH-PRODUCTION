import os
import base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

RAW_KEY = "hK4yCgi8vDoO216eoLKb244RwSvIth8XXncaX/uJjhI="
AES_KEY = base64.b64decode(RAW_KEY)

def _strip_hex_header(data: bytes) -> bytes:
    """
    Removes ASCII hex prefix from UFDR vault files
    """
    i = 0
    for b in data:
        if chr(b) not in "0123456789abcdefABCDEF":
            break
        i += 1
    return data[i:]

def decrypt_bytes(enc_data: bytes) -> bytes:
    if not enc_data:
        raise ValueError("Empty file")

    # JSON passthrough
    if enc_data.startswith(b"{") or enc_data.startswith(b"["):
        return enc_data

    # Remove vault header
    raw = _strip_hex_header(enc_data)

    if len(raw) < 28:
        raise ValueError("Ciphertext too short")

    nonce = raw[:12]
    ciphertext = raw[12:]

    return AESGCM(AES_KEY).decrypt(nonce, ciphertext, None)
