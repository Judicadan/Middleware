
import hmac, hashlib, time
from typing import Tuple
from fastapi import HTTPException
from app.config import settings
from app.security.antireplay import replay_cache
from app.models.bank import Bank

def content_sha256_hex(body: bytes) -> str:
    return hashlib.sha256(body or b"").hexdigest()

def canonical_string(method: str, path: str, ts: str, client_id: str, body_sha256_hex: str) -> str:
    return "\n".join([method.upper(), path, ts, client_id, body_sha256_hex])

def sign_hex(secret: str, canonical: str) -> str:
    return hmac.new(secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()

def verify_incoming_request(*, bank: Bank, method: str, path: str, headers, body: bytes) -> Tuple[str, str, str | None]:
    """
    Vérifie HMAC/Timestamp/Anti-rejeu.
    Retourne: (client_id, body_sha256_hex, used_key_id)
    """
    h_client = settings.signature_header_client_id
    h_ts     = settings.signature_header_timestamp
    h_body   = settings.signature_header_content_sha256
    h_sig    = settings.signature_header_signature
    h_kid    = settings.signature_header_key_id

    client_id     = headers.get(h_client)
    ts            = headers.get(h_ts)
    body_sha_hdr  = (headers.get(h_body) or "").lower()
    sig_hdr       = (headers.get(h_sig) or "").lower()
    req_key_id    = headers.get(h_kid)

    if not all([client_id, ts, body_sha_hdr, sig_hdr]):
        raise HTTPException(status_code=401, detail="Missing HMAC headers")

    if not bank or not bank.is_active or bank.client_id != client_id:
        raise HTTPException(status_code=401, detail="Unknown client")

    # Choix du secret selon key id (rotation)
    used_key_id = None
    secret = None
    if req_key_id:
        if bank.hmac_key_id and req_key_id == bank.hmac_key_id and bank.hmac_secret:
            secret, used_key_id = bank.hmac_secret, bank.hmac_key_id
        elif bank.hmac_prev_key_id and req_key_id == bank.hmac_prev_key_id and bank.hmac_secret_prev:
            secret, used_key_id = bank.hmac_secret_prev, bank.hmac_prev_key_id
        else:
            raise HTTPException(status_code=401, detail="Unknown key id")
    else:
        # rétrocompatibilité : pas de key id -> secret courant s'il existe
        if bank.hmac_secret:
            secret, used_key_id = bank.hmac_secret, bank.hmac_key_id
        else:
            raise HTTPException(status_code=401, detail="HMAC not configured")

    # Fenêtre temporelle
    try:
        ts_int = int(ts)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid timestamp")
    drift = settings.signature_allowed_drift_seconds
    now = int(time.time())
    if abs(now - ts_int) > drift:
        raise HTTPException(status_code=401, detail="Stale request")

    # Hash du corps
    body_sha_calc = content_sha256_hex(body).lower()
    if body_sha_calc != body_sha_hdr:
        raise HTTPException(status_code=401, detail="Body hash mismatch")

    # Signature
    canonical = canonical_string(method, path, ts, client_id, body_sha_calc)
    expected_hex = sign_hex(secret, canonical).lower()
    if not hmac.compare_digest(expected_hex, sig_hdr):
        raise HTTPException(status_code=401, detail="Invalid signature")

    # Anti-rejeu
    key = f"{client_id}:{sig_hdr}"
    if replay_cache.seen(key, ttl=drift * 2):
        raise HTTPException(status_code=401, detail="Replay detected")

    return client_id, body_sha_calc, used_key_id
