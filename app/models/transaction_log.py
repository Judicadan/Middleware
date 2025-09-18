import enum
from datetime import datetime, timezone
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import String, Integer, DateTime, Enum
from app.db.base import Base

class TxStatus(str, enum.Enum):
    ACCEPTED = "ACCEPTED"
    SENT_OK = "SENT_OK"
    RETRYING = "RETRYING"
    FAILED = "FAILED"

class TransactionLog(Base):
    __tablename__ = "transaction_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tx_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    target: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[TxStatus] = mapped_column(Enum(TxStatus), default=TxStatus.ACCEPTED, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc), nullable=False
    )

# Preuve non sensible
    body_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sig_key_id: Mapped[str | None]  = mapped_column(String(40), nullable=True)