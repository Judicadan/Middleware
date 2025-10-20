from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import String, Integer, Boolean
from app.db.base import Base

class Microfinance(Base):
    __tablename__ = "microfinances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    api_base_url: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_email: Mapped[str] = mapped_column(String(255), nullable=True)
    contact_webhook: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # NEW: format attendu côté MFI: "JSON" | "XML" | "SOAP"
    expected_format: Mapped[str] = mapped_column(String(10), default="JSON", nullable=False)

    # NEW: pour SOAP si la MFI exige un SOAPAction spécifique (facultatif)
    soap_action: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Clés HMAC pour signature entrante
    hmac_key_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    hmac_secret: Mapped[str | None] = mapped_column(String(255), nullable=True)
    hmac_prev_key_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    hmac_secret_prev: Mapped[str | None] = mapped_column(String(255), nullable=True)

