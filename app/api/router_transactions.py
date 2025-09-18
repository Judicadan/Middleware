# app/api/router_transactions.py
from fastapi import APIRouter, Depends, Request, status, BackgroundTasks, HTTPException
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from typing import Optional

from app.config import settings
from app.security.oauth2 import require_scope, oauth2_scheme
from app.db.session import get_db, SessionLocal
from app.models.microfinance import Microfinance
from app.models.bank import Bank
from app.services.transformer import normalize_from_body
from app.services.transmitter import send_to_mfi
from app.services.audit_log import mark_accepted, mark_sent_ok, mark_failed, mark_retrying
from app.services.retry_queue import queue
from app.schemas.transactions import TransactionAck, NormalizedTransaction
from app.security.signatures import verify_incoming_request
from app.services.webhooks import notify_bank_status
from app.models.transaction_log import TxStatus


router = APIRouter(prefix="/transactions", tags=["transactions"])

async def _deliver_task(
    tx_id: str,
    norm_dict: dict,
    raw_pack: dict,
    mfi_name: str,
    bank_id: int | None,
    bank_name: str,
):

    inst: Optional[Microfinance] = None
    bank_obj: Optional[Bank] = None

    # Recrée un contexte DB propre
    db = SessionLocal()
    try:
        inst = db.query(Microfinance).filter(Microfinance.name.ilike(mfi_name)).one_or_none()
        if bank_id:
            bank_obj = db.query(Bank).filter(Bank.id == bank_id).one_or_none()
    finally:
        db.close()

    # MFI introuvable/inactive -> FAILED + webhook
    if not inst or not inst.is_active:
        mark_failed(tx_id)
        # notifier la banque si webhook présent
        await notify_bank_status(
            bank_obj,
            tx_id=tx_id,
            source=bank_name,
            target=mfi_name,
            status=TxStatus.FAILED,
            reason="API Microfinance indisponible",
        )
        return

    # Envoi à la MFI
    norm = NormalizedTransaction(**norm_dict)
    ok = await send_to_mfi(inst, norm)  # inst est l'objet Microfinance (JSON/XML/SOAP)

    if ok:
        mark_sent_ok(tx_id)
        await notify_bank_status(
            bank_obj,
            tx_id=tx_id,
            source=bank_name,
            target=norm.mfi_name,
            status=TxStatus.SENT_OK,
        )
    else:
        queue.put(tx_id, {"norm": norm_dict, "raw": raw_pack, "bank": {"id": bank_id, "name": bank_name}})
        mark_retrying(tx_id, 0)
        await notify_bank_status(
            bank_obj,
            tx_id=tx_id,
            source=bank_name,
            target=norm.mfi_name,
            status=TxStatus.RETRYING,
            reason="Mise en retry queue",
        )


@router.post("/", response_model=TransactionAck, status_code=status.HTTP_202_ACCEPTED,
             dependencies=[Depends(require_scope("tx:write"))])
async def receive_transaction(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    token: str = Depends(oauth2_scheme),
):
    # -- 0) Lire les bytes & Content-Type une seule fois
    ctype = (request.headers.get("content-type") or "").split(";")[0].lower()
    body_bytes = await request.body()

    # -- 1) Identifier la banque via HMAC (x-client-id) et vérifier la signature
    h_client = settings.signature_header_client_id
    client_id = request.headers.get(h_client)
    bank = db.query(Bank).filter(Bank.client_id == client_id, Bank.is_active == True).one_or_none()

    used_key_id = None
    body_sha = None
    if settings.hmac_required or (bank and bank.hmac_secret):
        _, body_sha, used_key_id = verify_incoming_request(
            bank=bank,
            method=request.method,
            path=request.url.path,
            headers=request.headers,
            body=body_bytes,
        )

    # -- 2) Extraire l'identité du token et imposer le binding token↔HMAC (même banque)
    try:
        payload = jwt.decode(token, settings.app_secret_key, algorithms=["HS256"])
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    token_bank_id = payload.get("bank_id")
    if not bank or not token_bank_id or token_bank_id != bank.id:
        # Le token (sub/bank_id) doit correspondre à la banque identifiée par x-client-id
        raise HTTPException(status_code=401, detail="Token/Signature bank mismatch")

    bank_name = payload.get("bank_name") or bank.name
    bank_id = token_bank_id

    # -- 3) Normalisation à partir des bytes déjà lus
    tx_id, norm, raw_pack = normalize_from_body(ctype, body_bytes)

    # -- 4) Journal + accusé immédiat (avec empreinte et key id)
    mark_accepted(
        tx_id,
        source=bank_name,
        target=norm.mfi_name,
        body_sha256=body_sha,
        sig_key_id=used_key_id,
    )

    # -- 5) Envoi immédiat via BackgroundTasks (fiable)
    background_tasks.add_task(
        _deliver_task,
        tx_id=tx_id,
        norm_dict=norm.model_dump(),
        raw_pack=raw_pack,
        mfi_name=norm.mfi_name,
        bank_id=bank_id,
        bank_name=bank_name,
    )

    return TransactionAck(status="accepted", delivery="processing", tx_id=tx_id)
