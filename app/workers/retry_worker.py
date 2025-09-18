import asyncio
from app.services.retry_queue import queue
from app.services.transmitter import send_to_mfi
from app.services.audit_log import mark_retrying, mark_failed, mark_sent_ok
from app.services.retention import on_delivery_success, on_delivery_expired
from app.db.session import SessionLocal
from app.models.microfinance import Microfinance
from app.models.bank import Bank
from app.schemas.transactions import NormalizedTransaction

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
                    return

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
                    return

                ok = await send_to_mfi(inst.api_base_url, norm)
                if ok:
                    on_delivery_success(it.id)
                    queue.delete(it.id)
                    mark_sent_ok(it.id)
                else:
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
                    else:
                        mark_retrying(it.id, it.attempts)
            tasks.append(asyncio.create_task(handle()))
        if tasks:
            await asyncio.gather(*tasks)
        await asyncio.sleep(1)
