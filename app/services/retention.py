from typing import Optional
from app.services import notifier

def on_delivery_success(tx_id: str):
    pass

def on_delivery_expired(
    tx_id: str,
    *,
    mfi_name: Optional[str],
    mfi_contact_email: Optional[str],
    mfi_contact_webhook: Optional[str],
    bank_name: Optional[str],
    bank_contact_email: Optional[str],
    bank_contact_webhook: Optional[str],   # <--- AJOUT
):
    notifier.notify_mfi_unavailable(
        tx_id=tx_id,
        mfi_name=mfi_name,
        contact_email=mfi_contact_email,
        contact_webhook=mfi_contact_webhook,
    )
    notifier.notify_bank_failure(
        tx_id=tx_id,
        bank_name=bank_name,
        contact_email=bank_contact_email,
        contact_webhook=bank_contact_webhook,  # <--- AJOUT
    )
