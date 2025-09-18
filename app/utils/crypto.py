import os, json
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def encrypt_dict(data: dict, key: bytes) -> bytes:
    aes = AESGCM(key)
    nonce = os.urandom(12)
    ct = aes.encrypt(nonce, json.dumps(data).encode("utf-8"), None)
    return nonce + ct  # on préfixe le nonce

def decrypt_dict(blob: bytes, key: bytes) -> dict:
    aes = AESGCM(key)
    nonce, ct = blob[:12], blob[12:]
    pt = aes.decrypt(nonce, ct, None)
    return json.loads(pt.decode("utf-8"))
