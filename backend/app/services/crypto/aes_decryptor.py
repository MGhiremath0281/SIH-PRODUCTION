import base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

RAW_KEY = "hK4yCgi8vDoO216eoLKb244RwSvIth8XXncaX/uJjhI="
AES_KEY = base64.b64decode(RAW_KEY)


def decrypt_bytes(enc_data: bytes) -> bytes:
    """
    Decrypt file bytes used during ingestion pipeline.

    - If file is already plaintext JSON, return as-is.
    - Otherwise decrypt AES-GCM [nonce + ciphertext+tag]
    """
    if not enc_data:
        raise ValueError("Empty encrypted file")

    # Already JSON → skip decryption
    if enc_data.startswith(b"{") or enc_data.startswith(b"["):
        return enc_data

    if len(enc_data) < 12 + 16:
        raise ValueError("UFDR encrypted file too short to contain nonce+tag")

    nonce = enc_data[:12]
    ciphertext = enc_data[12:]

    aes = AESGCM(AES_KEY)
    try:
        decrypted = aes.decrypt(nonce, ciphertext, None)
    except Exception as e:
        print("\n\n🔥 AES DECRYPT FAILED 🔥")
        print("Nonce:", nonce)
        print("Ciphertext first 32 bytes:", ciphertext[:32])
        print("Error:", e)
        raise

    return decrypted
