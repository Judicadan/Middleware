from pydantic import BaseModel, Field, EmailStr

class BankCreate(BaseModel):
    name: str = Field(min_length=2)
    client_id: str = Field(min_length=3)
    client_secret: str = Field(min_length=6)
    contact_email: EmailStr | None = None
    contact_webhook: str | None = None  # <--- AJOUT (URL en texte libre pour le moment)

class BankOut(BaseModel):
    id: int
    name: str
    client_id: str
    contact_email: EmailStr | None = None
    contact_webhook: str | None = None  # <--- AJOUT
    is_active: bool

    class Config:
        from_attributes = True
