from pydantic import BaseModel, Field, field_validator

class NormalizedTransaction(BaseModel):
    first_name: str = Field(min_length=1)
    last_name: str  = Field(min_length=1)
    mfi_name: str   = Field(min_length=1)
    amount: float
    currency: str   = Field(min_length=3, max_length=3)
    external_tx_id: str = Field(min_length=1)

    @field_validator("currency")
    @classmethod
    def _upper_currency(cls, v: str) -> str:
        return v.upper()

class TransactionAck(BaseModel):
    status: str
    delivery: str
    tx_id: str
