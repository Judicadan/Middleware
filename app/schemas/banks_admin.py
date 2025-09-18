# app/schemas/banks_admin.py
from pydantic import BaseModel, Field, AnyHttpUrl
from typing import Optional

class BankCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    client_id: Optional[str] = None           # si None, généré
    client_secret: Optional[str] = None       # si None, généré et renvoyé une seule fois
    contact_webhook: Optional[AnyHttpUrl] = None
    is_active: bool = True
    # HMAC (clé active). Si None, généré et renvoyé une seule fois
    hmac_key_id: Optional[str] = None
    hmac_secret: Optional[str] = None

class BankUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    contact_webhook: Optional[AnyHttpUrl] = None
    is_active: Optional[bool] = None

class BankOut(BaseModel):
    id: int
    name: str
    client_id: str
    contact_webhook: Optional[AnyHttpUrl] = None
    is_active: bool
    hmac_key_id: Optional[str] = None

    class Config:
        from_attributes = True

class BankCreated(BaseModel):
    # Renvoyé UNIQUEMENT à la création (ou reset secret)
    id: int
    name: str
    client_id: str
    client_secret: str
    contact_webhook: Optional[AnyHttpUrl] = None
    is_active: bool
    hmac_key_id: Optional[str] = None
    hmac_secret: Optional[str] = None
