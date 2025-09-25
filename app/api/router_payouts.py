# app/api/router_payouts.py
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from datetime import datetime, timezone
import hashlib
import httpx
import json

from app.db.session import get_db
from app.models.bank import Bank
from app.models.transaction_log import TransactionLog, TxStatus
from app.security.oauth2 import oauth2_scheme, require_scope

router = APIRouter(tags=["payouts"])

class PayoutIn(BaseModel):
    mfiName: str = Field(..., min_length=2, max_length=120)
    bankName: str = Field(..., min_length=2, max_length=120)
    customerAccount: str = Field(..., min_length=4, max_length=64)
    amount: float
    currency: str = Field(..., min_length=3, max_length=3)
    transactionId: str = Field(..., min_length=6, max_length=64)
    note: str | None = None

@router.post(
    "/payouts/",
    dependencies=[Depends(oauth2_scheme), Depends(require_scope("admin:write"))],
)
def create_payout(p: PayoutIn, db: Session = Depends(get_db)):
    # 1) Vérifie la banque
    bank = db.query(Bank).filter(Bank.name == p.bankName, Bank.is_active == True).one_or_none()
    if not bank:
        raise HTTPException(status_code=404, detail="Bank not found")

    # 2) Log initial (ACCEPTED)
    body_json = p.model_dump_json()
    body_sha = hashlib.sha256(body_json.encode("utf-8")).hexdigest()

    log = TransactionLog(
        tx_id=p.transactionId,
        source=p.mfiName,
        target=p.bankName,
        status=TxStatus.ACCEPTED,
        body_sha256=body_sha,
        sig_key_id=bank.hmac_key_id,  # informatif
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(log)
    db.commit()

    # 3) Notification best-effort vers la banque (si un webhook est configuré)
    notified = False
    if bank.contact_webhook:
        payload = {
            "type": "PAYOUT_REQUEST",
            "tx_id": p.transactionId,
            "mfi": p.mfiName,
            "amount": p.amount,
            "currency": p.currency,
            "customer_account": p.customerAccount,
            "note": p.note,
        }
        try:
            with httpx.Client(timeout=10) as client:
                r = client.post(bank.contact_webhook, json=payload)
            notified = r.status_code in (200, 201, 202, 204)
        except Exception:
            notified = False

    # 4) Mise à jour du log
    log.status = TxStatus.SENT_OK if notified else TxStatus.ACCEPTED
    log.updated_at = datetime.now(timezone.utc)
    db.add(log)
    db.commit()

    return {"tx_id": p.transactionId, "notified": notified}
