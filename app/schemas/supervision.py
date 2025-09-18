# app/schemas/supervision.py
from pydantic import BaseModel
from typing import Optional, List, Dict
from datetime import datetime

class TransactionLogOut(BaseModel):
    id: int
    tx_id: str
    source: str
    target: str
    status: str
    created_at: datetime
    updated_at: Optional[datetime] = None
    body_sha256: Optional[str] = None
    sig_key_id: Optional[str] = None

    class Config:
        from_attributes = True

class TransactionLogList(BaseModel):
    total: int
    items: List[TransactionLogOut]

class StatsOut(BaseModel):
    since: datetime
    by_status: Dict[str, int]
    top_sources: List[Dict[str, int]]
    top_targets: List[Dict[str, int]]

class HealthOut(BaseModel):
    db_ok: bool
    db_version: Optional[str] = None
    app_env: str
    app_name: str
