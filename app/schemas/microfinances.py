# app/schemas/microfinances.py
from pydantic import BaseModel, AnyHttpUrl, Field, field_validator
from typing import Optional, Literal

ExpectedFormat = Literal["JSON", "XML", "SOAP"]

class MicrofinanceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    api_base_url: AnyHttpUrl
    expected_format: ExpectedFormat
    soap_action: Optional[str] = None
    is_active: bool = True

    @field_validator("expected_format")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.upper()

class MicrofinanceUpdate(BaseModel):
    # Tous les champs optionnels pour un PATCH partiel
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    api_base_url: Optional[AnyHttpUrl] = None
    expected_format: Optional[ExpectedFormat] = None
    soap_action: Optional[str] = None
    is_active: Optional[bool] = None

    @field_validator("expected_format")
    @classmethod
    def _upper(cls, v: Optional[str]) -> Optional[str]:
        return v.upper() if v else v

class MicrofinanceOut(BaseModel):
    id: int
    name: str
    api_base_url: AnyHttpUrl
    expected_format: ExpectedFormat
    soap_action: Optional[str] = None
    is_active: bool

    class Config:
        from_attributes = True
