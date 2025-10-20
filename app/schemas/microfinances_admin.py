from pydantic import BaseModel, AnyHttpUrl, Field, field_validator
from typing import Literal

ExpectedFormat = Literal["JSON", "XML", "SOAP"]

class MicrofinanceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    api_base_url: AnyHttpUrl
    expected_format: ExpectedFormat
    soap_action: str | None = None
    is_active: bool = True
    # optionnel : permettre d'importer une clé existante
    hmac_key_id: str | None = None
    hmac_secret: str | None = None

    @field_validator("expected_format")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.upper()

class MicrofinanceUpdate(BaseModel):
    name: str | None = None
    api_base_url: AnyHttpUrl | None = None
    expected_format: ExpectedFormat | None = None
    soap_action: str | None = None
    is_active: bool | None = None

class MicrofinanceOut(BaseModel):
    id: int
    name: str
    api_base_url: AnyHttpUrl
    expected_format: ExpectedFormat
    soap_action: str | None = None
    is_active: bool
    # expose le key_id (pas le secret)
    hmac_key_id: str | None = None

    class Config:
        from_attributes = True

class MicrofinanceCreated(MicrofinanceOut):
    # renvoyé UNE SEULE FOIS à la création
    hmac_secret: str | None = None
