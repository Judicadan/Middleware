# app/services/webhooks.py
import logging
from typing import Optional
import httpx

from app.models.bank import Bank
from app.models.transaction_log import TxStatus

logger = logging.getLogger(__name__)

async def _post_json(url: str, payload: dict, timeout: float = 5.0) -> bool:
    """
    Envoie un POST JSON simple (200/201/202/204 = OK).
    En prod, tu peux ajouter une signature HMAC du payload si besoin.
    """
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            r = await client.post(url, json=payload, headers={"Content-Type": "application/json"})
        logger.info("Webhook POST %s -> %s", url, r.status_code)
        return r.status_code in (200, 201, 202, 204)
    except Exception as e:
        logger.exception("Webhook POST %s échoué: %s", url, e)
        return False

def _status_text(st: TxStatus | str) -> str:
    # Enum -> "SENT_OK", "FAILED", etc.
    if isinstance(st, str):
        return st
    return getattr(st, "name", str(st))

async def notify_bank_status(
    bank: Optional[Bank],
    *,
    tx_id: str,
    source: str,
    target: str,
    status: TxStatus | str,
    reason: Optional[str] = None,
) -> None:
    """
    Notifie la banque si un webhook est renseigné.
    """
    if not bank or not bank.contact_webhook:
        return

    payload = {
        "event": "transaction.status",
        "tx_id": tx_id,
        "source": source,   # banque
        "target": target,   # microfinance
        "status": _status_text(status),
    }
    if reason:
        payload["reason"] = reason

    await _post_json(bank.contact_webhook, payload)
