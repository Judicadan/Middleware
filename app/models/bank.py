from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import String, Integer, Boolean, DateTime, Text
from datetime import datetime, timezone
from app.db.base import Base

class Bank(Base):
    __tablename__ = "banks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)

    client_id: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    client_secret_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    contact_webhook: Mapped[str | None] = mapped_column(String(255), nullable=True)  # <--- AJOUT

    hmac_secret: Mapped[str | None] = mapped_column(Text, nullable=True)
    public_key_pem: Mapped[str | None] = mapped_column(Text, nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    
    # Clé HMAC active
    hmac_key_id: Mapped[str | None]       = mapped_column(String(40), nullable=True)
    hmac_secret: Mapped[str | None]       = mapped_column(String(255), nullable=True)

    # Clé HMAC précédente (pour rotation en douceur)
    hmac_prev_key_id: Mapped[str | None]  = mapped_column(String(40), nullable=True)
    hmac_secret_prev: Mapped[str | None]  = mapped_column(String(255), nullable=True)
