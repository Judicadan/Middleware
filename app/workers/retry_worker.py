# app/workers/retry_worker.py
import asyncio
import json
import time
import hmac
import hashlib
import base64
from urllib.parse import urlsplit
import httpx

from app.services.retry_queue import queue
from app.services.transmitter import send_to_mfi
from app.services.audit_log import mark_retrying, mark_failed, mark_sent_ok
from app.services.retention import on_delivery_success, on_delivery_expired
from app.db.session import SessionLocal
from app.models.microfinance import Microfinance
from app.models.bank import Bank
from app.schemas.transactions import NormalizedTransaction


# ====== Helpers HMAC signature (mêmes règles que le reste du projet) ======

def _b64url(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")

def _sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def _ensure_trailing_slash(p: str) -> str:
    return p if p.endswith("/") else p + "/"

def _canon(method: str, path: str, ts: str, body_sha: str) -> bytes:
    # canonical string: method \n path(with trailing slash) \n timestamp \n sha256(body)
    return f"{method}\n{path}\n{ts}\n{body_sha}".encode("utf-8")

async def _post_signed_json(url: str, client_id: str, key_id: str, secret: str, payload: dict, timeout: int = 10) -> bool:
    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    body_sha = _sha256_hex(body)
    parsed = urlsplit(url)
    path = _ensure_trailing_slash(parsed.path or "/")
    ts = str(int(time.time()))
    msg = _canon("POST", path, ts, body_sha)
    sig = _b64url(hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).digest())
    headers = {
        "Content-Type": "application/json",
        "X-CLIENT-ID": client_id,
        "X-KEY-ID":    key_id,
        "X-TIMESTAMP": ts,
        "X-SIGNATURE": sig,
    }
    try:
        async with httpx.AsyncClient(timeout=timeout) as c:
            r = await c.post(url, headers=headers, content=body)
        return r.status_code in (200, 201, 202, 204)
    except Exception:
        return False

async def _notify_definitive_failure(
    tx_id: str,
    norm: NormalizedTransaction,
    inst: Microfinance | None,
    bank: Bank | None,
    bank_name_from_payload: str | None,
):
    """
    Best-effort, pas de retry ici (pour éviter les boucles).
    - Notifie la BANQUE: DELIVERY_FAILED (signé avec la clé de la banque)
    - Notifie la MFI:    INBOUND_FAILED  (signé avec la clé de la MFI)
    Message uniforme: "indisponibilité du système destinataire"
    """
    reason = "indisponibilité du système destinataire"

    # 1) Banque (si on a les infos nécessaires)
    if bank and bank.contact_webhook and bank.hmac_key_id and bank.hmac_secret:
        payload_bank = {
            "type": "DELIVERY_FAILED",
            "tx_id": tx_id,
            "mfi": norm.mfi_name,
            "reason": reason,
        }
        # client_id = bank.client_id (identifiant lisible côté banque)
        await _post_signed_json(
            url=bank.contact_webhook,
            client_id=bank.client_id,
            key_id=bank.hmac_key_id,
            secret=bank.hmac_secret,
            payload=payload_bank,
        )

    # 2) Microfinance (si on a un webhook + clés)
    if inst and inst.contact_webhook and getattr(inst, "hmac_key_id", None) and getattr(inst, "hmac_secret", None):
        payload_mfi = {
            "type": "INBOUND_FAILED",
            "tx_id": tx_id,
            "bank": (bank.name if bank else bank_name_from_payload),
            "reason": reason,
        }
        # client_id = inst.name (identifiant lisible côté MFI)
        await _post_signed_json(
            url=inst.contact_webhook,
            client_id=inst.name,
            key_id=inst.hmac_key_id,
            secret=inst.hmac_secret,
            payload=payload_mfi,
        )


# ========================= Boucle de retry =========================

async def run_retry_loop():
    while True:
        tasks = []
        for item in list(queue.get_due()):
            async def handle(it=item):
                payload = queue.read_payload(it)
                norm = NormalizedTransaction(**payload["norm"])
                bank_id = (payload.get("bank") or {}).get("id")
                bank_name = (payload.get("bank") or {}).get("name")

                db = SessionLocal()
                try:
                    inst = db.query(Microfinance).filter(Microfinance.name.ilike(norm.mfi_name)).one_or_none()
                    bank = db.query(Bank).filter(Bank.id == bank_id).one_or_none() if bank_id else None
                finally:
                    db.close()

                # TTL atteint -> notifs + purge + FAILED
                if queue.is_expired(it):
                    tx_id = it.id
                    queue.delete(tx_id)

                    # rétention/housekeeping existants (inchangé)
                    on_delivery_expired(
                        tx_id,
                        mfi_name=norm.mfi_name,
                        mfi_contact_email=(inst.contact_email if inst else None),
                        mfi_contact_webhook=(inst.contact_webhook if inst else None),
                        bank_name=(bank.name if bank else bank_name),
                        bank_contact_email=(bank.contact_email if bank else None),
                        bank_contact_webhook=(bank.contact_webhook if bank else None),
                    )
                    mark_failed(tx_id)

                    # ✅ notifications best-effort standardisées (pas de retry ici)
                    await _notify_definitive_failure(tx_id, norm, inst, bank, bank_name)
                    return

                # MFI introuvable/inactive -> échec direct
                if not inst or not inst.is_active:
                    tx_id = it.id
                    queue.delete(tx_id)

                    on_delivery_expired(
                        tx_id,
                        mfi_name=norm.mfi_name, mfi_contact_email=None, mfi_contact_webhook=None,
                        bank_name=(bank.name if bank else bank_name), bank_contact_email=(bank.contact_email if bank else None),
                        bank_contact_webhook=(bank.contact_webhook if bank else None),
                    )
                    mark_failed(tx_id)

                    # ✅ notifications best-effort
                    await _notify_definitive_failure(tx_id, norm, inst, bank, bank_name)
                    return

                # Tentative d’envoi vers la MFI (inchangé)
                ok = await send_to_mfi(inst.api_base_url, norm)
                if ok:
                    on_delivery_success(it.id)
                    queue.delete(it.id)
                    mark_sent_ok(it.id)
                else:
                    # marque retry; si plus de slot, échec définitif
                    if not queue.mark_retry(it):
                        tx_id = it.id
                        queue.delete(tx_id)

                        on_delivery_expired(
                            tx_id,
                            mfi_name=norm.mfi_name,
                            mfi_contact_email=(inst.contact_email if inst else None),
                            mfi_contact_webhook=(inst.contact_webhook if inst else None),
                            bank_name=(bank.name if bank else bank_name),
                            bank_contact_email=(bank.contact_email if bank else None),
                            bank_contact_webhook=(bank.contact_webhook if bank else None),
                        )
                        mark_failed(tx_id)

                        # ✅ notifications best-effort
                        await _notify_definitive_failure(tx_id, norm, inst, bank, bank_name)
                    else:
                        mark_retrying(it.id, it.attempts)

            tasks.append(asyncio.create_task(handle()))
        if tasks:
            await asyncio.gather(*tasks)
        await asyncio.sleep(1)
