# app/services/audit_log.py
from app.db.session import SessionLocal
from app.models.transaction_log import TransactionLog, TxStatus
from datetime import datetime

def mark_accepted(tx_id: str, *, source: str, target: str, body_sha256: str | None = None, sig_key_id: str | None = None):
    db = SessionLocal()
    try:
        log = TransactionLog(
            tx_id=tx_id,
            source=source,
            target=target,
            status=TxStatus.ACCEPTED,
            body_sha256=body_sha256,
            sig_key_id=sig_key_id,
        )
        db.add(log); db.commit()
    finally:
        db.close()

def _commit(obj):
    db = SessionLocal()
    try:
        db.add(obj)
        db.commit()
    finally:
        db.close()

def _update_status(tx_id: str, status: TxStatus):
    db = SessionLocal()
    try:
        row = db.query(TransactionLog).filter(TransactionLog.tx_id == tx_id).one_or_none()
        if row:
            row.status = status
            db.commit()
    finally:
        db.close()

def mark_accepted(tx_id: str, source: str, target: str):
    _commit(TransactionLog(tx_id=tx_id, source=source, target=target, status=TxStatus.ACCEPTED))

def mark_sent_ok(tx_id: str):
    _update_status(tx_id, TxStatus.SENT_OK)

def mark_failed(tx_id: str):
    _update_status(tx_id, TxStatus.FAILED)

def mark_retrying(tx_id: str, attempts: int):
    _update_status(tx_id, TxStatus.RETRYING)
