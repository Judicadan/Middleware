# app/api/router_banks_admin.py
# app/api/router_banks_admin.py
from fastapi import APIRouter, Depends, HTTPException, status, Query, Body
from sqlalchemy.orm import Session
from sqlalchemy import func
import secrets, re

from app.security.oauth2 import require_scope, oauth2_scheme  # ✅ un seul import
from app.db.session import get_db
from app.models.bank import Bank
from app.schemas.banks_admin import BankCreate, BankUpdate, BankOut, BankCreated
from app.security.hashing import hash_secret as hash_password

router = APIRouter(prefix="/admin/banks", tags=["admin-banks"])


def _slugify(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "bank"

def _gen_secret() -> str:
    return secrets.token_urlsafe(32)

@router.post("/", response_model=BankCreated, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_scope("admin:write"))])
def create_bank(payload: BankCreate, db: Session = Depends(get_db)):
    client_id = payload.client_id or f"{_slugify(payload.name)}-{secrets.token_hex(4)}"
    exists = db.query(Bank).filter(Bank.client_id == client_id).one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="client_id already exists")

    client_secret = payload.client_secret or _gen_secret()
    hmac_key_id = payload.hmac_key_id or "k1"
    hmac_secret = payload.hmac_secret or _gen_secret()

    bank = Bank(
        name=payload.name,
        client_id=client_id,
        contact_webhook=str(payload.contact_webhook) if payload.contact_webhook else None,
        is_active=payload.is_active,
        hmac_key_id=hmac_key_id,
        hmac_secret=hmac_secret,
        hmac_prev_key_id=None,
        hmac_secret_prev=None,
    )

    # Stockage secret: hash si la colonne hash existe, sinon clair si disponible
    if hasattr(Bank, "client_secret_hash"):
        bank.client_secret_hash = hash_password(client_secret)
    elif hasattr(Bank, "client_secret"):
        bank.client_secret = client_secret
    else:
        raise HTTPException(status_code=500, detail="Bank model missing client_secret(_hash) column")

    db.add(bank); db.commit(); db.refresh(bank)

    return BankCreated(
        id=bank.id,
        name=bank.name,
        client_id=bank.client_id,
        client_secret=client_secret,           # renvoyé une seule fois
        contact_webhook=bank.contact_webhook,
        is_active=bank.is_active,
        hmac_key_id=bank.hmac_key_id,
        hmac_secret=hmac_secret,               # renvoyé une seule fois
    )

@router.get("/", response_model=list[BankOut],
            dependencies=[Depends(require_scope("admin:read"))])
def list_banks(
    db: Session = Depends(get_db),
    q: str | None = Query(None, description="filtre nom ou client_id (contains)"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    query = db.query(Bank)
    if q:
        ql = q.lower()
        query = query.filter(
            (func.lower(Bank.name).contains(ql)) | (func.lower(Bank.client_id).contains(ql))
        )
    rows = query.order_by(Bank.id.desc()).offset(offset).limit(limit).all()
    return rows

@router.patch("/{bank_id}", response_model=BankOut,
              dependencies=[Depends(require_scope("admin:write"))])
def update_bank(bank_id: int, payload: BankUpdate, db: Session = Depends(get_db)):
    bank = db.query(Bank).filter(Bank.id == bank_id).one_or_none()
    if not bank:
        raise HTTPException(status_code=404, detail="Bank not found")

    if payload.name is not None:
        bank.name = payload.name
    if payload.contact_webhook is not None:
        bank.contact_webhook = str(payload.contact_webhook)
    if payload.is_active is not None:
        bank.is_active = payload.is_active

    db.commit(); db.refresh(bank)
    return bank


@router.post("/{bank_id}/rotate-hmac",
             dependencies=[Depends(require_scope("admin:write"))])
def rotate_hmac(bank_id: int, key_id: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    bank = db.query(Bank).filter(Bank.id == bank_id).one_or_none()
    if not bank:
        raise HTTPException(status_code=404, detail="Bank not found")
    bank.hmac_prev_key_id = bank.hmac_key_id
    bank.hmac_secret_prev = bank.hmac_secret
    bank.hmac_key_id = key_id
    bank.hmac_secret = _gen_secret()
    db.commit()
    return {
        "client_id": bank.client_id,
        "active_key": {"id": bank.hmac_key_id, "secret": bank.hmac_secret},     # montré une seule fois
        "prev_key": {"id": bank.hmac_prev_key_id, "secret": bank.hmac_secret_prev},
    }

@router.delete("/{bank_id}", status_code=204, dependencies=[Depends(require_scope("admin:write"))])
def delete_bank(bank_id: int, db: Session = Depends(get_db)):
    bank = db.get(Bank, bank_id)
    if not bank:
        raise HTTPException(status_code=404, detail="Bank not found")
    db.delete(bank)
    db.commit()


      