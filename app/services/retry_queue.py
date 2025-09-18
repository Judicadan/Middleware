import time, secrets
from dataclasses import dataclass
from typing import Dict, List
from app.config import settings
from app.utils.crypto import encrypt_dict, decrypt_dict

@dataclass
class RetryItem:
    id: str                # tx_id
    encrypted_payload: bytes
    attempts: int          # retries effectués (0..max)
    next_ts: float
    created_ts: float

class InMemoryEncryptedQueue:
    def __init__(self):
        self._store: Dict[str, RetryItem] = {}
        self._key = secrets.token_bytes(32)  # clé volatile (RAM)
        self.max_attempts: int = settings.retry_max_attempts  # DOIT être 3
        self.ttl: int = settings.retry_ttl_seconds           # DOIT être 180
        self.schedule: List[int] = self._make_schedule(self.ttl, self.max_attempts)
        # ex. TTL=180 & max_attempts=3 -> [45, 90, 135] (linéaire dans la fenêtre)

    def _make_schedule(self, ttl: int, max_attempts: int) -> List[int]:
        step = ttl / (max_attempts + 1)
        return [int(step * (i + 1)) for i in range(max_attempts)]

    def put(self, tx_id: str, payload: dict):
        now = time.time()
        # 1er retry planifié à created + schedule[0]
        next_ts = now + (self.schedule[0] if self.schedule else 60)
        self._store[tx_id] = RetryItem(
            id=tx_id,
            encrypted_payload=encrypt_dict(payload, self._key),
            attempts=0,
            next_ts=next_ts,
            created_ts=now,
        )

    def get_due(self):
        now = time.time()
        for item in list(self._store.values()):
            if item.next_ts <= now:
                yield item

    def mark_retry(self, item: RetryItem) -> bool:
        """
        Incrémente attempts et programme le prochain essai.
        Retourne False s'il n'y a PLUS d'essai restant.
        """
        item.attempts += 1
        if item.attempts >= self.max_attempts:
            return False  # plus d'essai à programmer
        delay_from_start = self.schedule[item.attempts]
        item.next_ts = item.created_ts + delay_from_start
        return True

    def delete(self, tx_id: str):
        self._store.pop(tx_id, None)

    def is_expired(self, item: RetryItem) -> bool:
        return (time.time() - item.created_ts) >= self.ttl

    def read_payload(self, item: RetryItem) -> dict:
        return decrypt_dict(item.encrypted_payload, self._key)

queue = InMemoryEncryptedQueue()
