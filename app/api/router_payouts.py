# app/api/router_payouts.py
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from urllib.parse import urlsplit
import os, time, hmac, hashlib, base64, httpx, json, asyncio

from app.db.session import get_db, SessionLocal
from app.models.bank import Bank
from app.models.transaction_log import TransactionLog, TxStatus
from app.models.microfinance import Microfinance
from app.config import settings  # pour la clé JWT admin si besoin
from jose import jwt, JWTError    # pour décoder un Bearer admin si autorisé

router = APIRouter(tags=["payouts"])

# ---------- Schéma d’entrée (avec accountTitle requis) ----------
class PayoutIn(BaseModel):
    mfiName: str = Field(..., min_length=2, max_length=120)
    bankName: str = Field(..., min_length=2, max_length=120)
    customerAccount: str = Field(..., min_length=4, max_length=64)
    accountTitle: str = Field(..., min_length=2, max_length=120)  # ✅ intitulé du compte
    amount: float = Field(..., gt=0)
    currency: str = Field(..., min_length=3, max_length=3)  # ex: XOF
    transactionId: str = Field(..., min_length=6, max_length=64)
    note: str | None = None

# ---------- Utils HMAC (mêmes règles que côté MFI -> middleware) ----------
def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def _canon(method: str, path_with_trailing_slash: str, ts: str, body_sha256_hex: str) -> bytes:
    return f"{method}\n{path_with_trailing_slash}\n{ts}\n{body_sha256_hex}".encode("utf-8")

def _ensure_trailing_slash(path: str) -> str:
    return path if path.endswith("/") else path + "/"

def _hmac_ok(secret: str, msg: bytes, signature_b64url: str) -> bool:
    mac = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).digest()
    expected = _b64url(mac)
    return hmac.compare_digest(expected, signature_b64url)

def _is_admin_authorized(request: Request) -> bool:
    """
    Option support: si ALLOW_ADMIN_PAYOUT=true et Authorization: Bearer <jwt admin>
    alors on autorise sans HMAC (utile pour des tests).
    """
    allow = os.getenv("ALLOW_ADMIN_PAYOUT", "false").lower() in ("1", "true", "yes")
    if not allow:
        return False
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return False
    token = auth.split(" ", 1)[1].strip()
    try:
        payload = jwt.decode(token, settings.app_secret_key, algorithms=["HS256"])
        scopes = payload.get("scopes", [])
        return "admin:write" in scopes
    except JWTError:
        return False

# ---------- Tentative webhook signée + Retry arrière-plan ----------
RETRY_DELAYS = [20, 60, 120]  # secondes

def _build_signed_headers_for_bank(bank: Bank, path_out: str, body_bytes: bytes) -> dict[str, str]:
    ts_out = str(int(time.time()))
    body_sha_out = _sha256_hex(body_bytes)
    msg_out = _canon("POST", path_out, ts_out, body_sha_out)
    sig_out = _b64url(hmac.new(bank.hmac_secret.encode("utf-8"), msg_out, hashlib.sha256).digest())
    return {
        "Content-Type": "application/json",
        # Noms d’en-têtes conservés comme dans ta version précédente (insensibles à la casse en HTTP)
        "X-CLIENT-ID": bank.client_id,
        "X-KEY-ID": bank.hmac_key_id or "k1",
        "X-TIMESTAMP": ts_out,
        "X-SIGNATURE": sig_out,
        # Idempotence best-effort côté banque (optionnel)
        "X-IDEMPOTENCY-KEY": f"{bank.client_id}:{ts_out}",
    }

async def _attempt_webhook_once(bank_id: int, webhook_url: str, payload: dict) -> bool:
    db = SessionLocal()
    try:
        bank = db.query(Bank).filter(Bank.id == bank_id, Bank.is_active == True).one_or_none()
        if not bank or not webhook_url or not bank.hmac_secret:
            return False

        # JSON stable pour hash & envoi
        body_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        parsed = urlsplit(webhook_url)
        path_out = _ensure_trailing_slash(parsed.path or "/")

        headers = _build_signed_headers_for_bank(bank, path_out, body_bytes)

        with httpx.Client(timeout=10) as client:
            r = client.post(webhook_url, content=body_bytes, headers=headers)
        return r.status_code in (200, 201, 202, 204)
    except Exception:
        return False
    finally:
        db.close()

async def _retry_payout_background(tx_id: str, bank_id: int, webhook_url: str, payload: dict):
    """
    3 essais après l’échec initial : 20s, 60s, 120s (≤ 3 min).
    Met à jour TransactionLog -> SENT_OK ou FAILED.
    """
    for delay in RETRY_DELAYS:
        await asyncio.sleep(delay)
        ok = await _attempt_webhook_once(bank_id, webhook_url, payload)

        db = SessionLocal()
        try:
            log = db.query(TransactionLog).filter(TransactionLog.tx_id == tx_id).one_or_none()
            if not log:
                db.close()
                continue
            log.updated_at = datetime.now(timezone.utc)
            if ok:
                log.status = TxStatus.SENT_OK
                db.commit()
                db.close()
                return
            else:
                log.status = TxStatus.RETRYING
                db.commit()
        finally:
            db.close()

    # Échec après 3 tentatives
    db = SessionLocal()
    try:
        log = db.query(TransactionLog).filter(TransactionLog.tx_id == tx_id).one_or_none()
        if log:
            log.status = TxStatus.FAILED
            log.updated_at = datetime.now(timezone.utc)
            db.commit()
    finally:
        db.close()

# ---------- Route ----------
@router.post("/payouts/")
async def create_payout(request: Request, p: PayoutIn, db: Session = Depends(get_db)):
    """
    Auth:
      - Par défaut: HMAC MFI (X-KEY-ID, X-TIMESTAMP, X-SIGNATURE) sur body+méthode+path (slash final)
      - Option support: si ALLOW_ADMIN_PAYOUT=true et Bearer admin:write -> OK sans HMAC
    """

    # --- 0) Authentification (HMAC MFI ou admin support)
    if not _is_admin_authorized(request):
        key_id = request.headers.get("x-key-id")
        ts = request.headers.get("x-timestamp")
        sig = request.headers.get("x-signature")
        if not key_id or not ts or not sig:
            raise HTTPException(status_code=401, detail="Missing HMAC headers")

        # Fenêtre de temps (±5 min)
        try:
            ts_i = int(ts)
        except Exception:
            raise HTTPException(status_code=401, detail="Invalid timestamp")
        now = int(time.time())
        if abs(now - ts_i) > 300:
            raise HTTPException(status_code=401, detail="Stale timestamp")

        # Identifie la MFI par son nom + active
        mfi = db.query(Microfinance).filter(
            Microfinance.name == p.mfiName, Microfinance.is_active == True
        ).one_or_none()
        if not mfi:
            raise HTTPException(status_code=404, detail="Microfinance not found or inactive")

        # Clés possibles pour ce key_id (courante et précédente)
        candidates: list[str] = []
        if mfi.hmac_key_id == key_id and mfi.hmac_secret:
            candidates.append(mfi.hmac_secret)
        if mfi.hmac_prev_key_id == key_id and mfi.hmac_secret_prev:
            candidates.append(mfi.hmac_secret_prev)
        if not candidates:
            raise HTTPException(status_code=401, detail="Unknown key_id for this microfinance")

        # Corps brut et hash
        body_bytes = await request.body()
        body_sha = _sha256_hex(body_bytes)

        # Path canonique avec slash final
        path = _ensure_trailing_slash(request.url.path)

        # Message à signer
        msg = _canon(request.method, path, ts, body_sha)

        # Vérifie la signature sur au moins une clé
        if not any(_hmac_ok(sec, msg, sig) for sec in candidates):
            raise HTTPException(status_code=401, detail="Invalid signature")

        mfi_name = mfi.name  # journalisation cohérente
    else:
        # mode admin (support)
        mfi_name = p.mfiName

    # --- 1) Validation métier / idempotence
    bank = db.query(Bank).filter(Bank.name == p.bankName, Bank.is_active == True).one_or_none()
    if not bank:
        raise HTTPException(status_code=404, detail="Bank not found or inactive")

    existing = db.query(TransactionLog).filter(TransactionLog.tx_id == p.transactionId).one_or_none()
    if existing:
        return {
            "tx_id": p.transactionId,
            "notified": existing.status == TxStatus.SENT_OK,
            "idempotent": True,
            "status": existing.status,
        }

    # --- 2) Log initial (ACCEPTED)
    body_sha_in = _sha256_hex(p.model_dump_json().encode("utf-8"))
    log = TransactionLog(
        tx_id=p.transactionId,
        source=mfi_name,
        target=p.bankName,
        status=TxStatus.ACCEPTED,
        body_sha256=body_sha_in,
        sig_key_id=bank.hmac_key_id,  # informatif
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(log)
    db.commit()

    # --- 3) Notification signée vers la banque (si webhook configuré)
    out_payload = {
        "type": "PAYOUT_REQUEST",
        "tx_id": p.transactionId,
        "mfi": mfi_name,
        "customer_account": p.customerAccount,
        "account_title": p.accountTitle,  # ✅ propagé
        "amount": p.amount,
        "currency": p.currency.upper(),
        "note": p.note,
    }

    notified = False
    if bank.contact_webhook and bank.hmac_key_id and bank.hmac_secret:
        notified = await _attempt_webhook_once(bank.id, bank.contact_webhook, out_payload)

    # --- 4) MAJ log + planification retry si besoin
    log = db.query(TransactionLog).filter(TransactionLog.tx_id == p.transactionId).one()
    log.updated_at = datetime.now(timezone.utc)

    if notified:
        log.status = TxStatus.SENT_OK
        db.commit()
        return {
            "tx_id": p.transactionId,
            "notified": True,
            "status": TxStatus.SENT_OK,
        }

    # Pas de webhook -> on reste en ACCEPTED (pas de retry possible)
    if not bank.contact_webhook:
        log.status = TxStatus.ACCEPTED
        db.commit()
        return {
            "tx_id": p.transactionId,
            "notified": False,
            "status": TxStatus.ACCEPTED,
            "message": "Aucun webhook configuré pour la banque",
        }

    # Webhook présent mais échec -> RETRYING + arrière-plan (3 essais ≤ 3 min)
    log.status = TxStatus.RETRYING
    db.commit()

    asyncio.create_task(_retry_payout_background(
        tx_id=p.transactionId,
        bank_id=bank.id,
        webhook_url=bank.contact_webhook,
        payload=out_payload,
    ))

    return {
        "tx_id": p.transactionId,
        "notified": False,
        "status": TxStatus.RETRYING,
        "retry_in_sec": RETRY_DELAYS[0],
    }
