from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.bank import Bank
from app.schemas.banks import BankCreate, BankOut
from app.security.hashing import hash_secret

router = APIRouter(prefix="/banks", tags=["banks"])

@router.post("/", response_model=BankOut)
def create_bank(body: BankCreate, db: Session = Depends(get_db)):
    if db.query(Bank).filter(Bank.client_id == body.client_id).first():
        raise HTTPException(status_code=409, detail="client_id already exists")
    if db.query(Bank).filter(Bank.name.ilike(body.name)).first():
        raise HTTPException(status_code=409, detail="name already exists")

    bank = Bank(
        name=body.name,
        client_id=body.client_id,
        client_secret_hash=hash_secret(body.client_secret),
        contact_email=body.contact_email,
        contact_webhook=body.contact_webhook,  # <--- AJOUT
        is_active=True,
    )
    db.add(bank)
    db.commit()
    db.refresh(bank)
    return bank
