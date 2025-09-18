# app/security/oauth2.py
from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.config import settings
from app.db.session import SessionLocal
from app.models.bank import Bank
from app.security.hashing import verify_password

ALGO = "HS256"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

def create_access_token(sub: str, scopes: list[str] | None = None, extra: dict | None = None) -> str:
    payload = {
        "sub": sub,
        "scopes": scopes or [],
        "exp": datetime.now(timezone.utc) + timedelta(seconds=settings.token_expire_seconds),
        "iat": datetime.now(timezone.utc),
        "iss": settings.app_name,
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.app_secret_key, algorithm=ALGO)

def authenticate_client(client_id: str, client_secret: str) -> Bank | None:
    """
    Auth côté banque si tu stockes un hash (client_secret_hash).
    Garde cette fonction: elle ne gêne pas les tokens admin.
    """
    db = SessionLocal()
    try:
        bank = db.query(Bank).filter(Bank.client_id == client_id, Bank.is_active == True).one_or_none()
        if bank and getattr(bank, "client_secret_hash", None) and verify_password(client_secret, bank.client_secret_hash):
            return bank
    finally:
        db.close()
    return None

# --- AJOUT: décodage robuste et réutilisable ---

def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.app_secret_key, algorithms=[ALGO]) or {}
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

def require_scope(required: str):
    def _dep(token: str = Depends(oauth2_scheme)):
        payload = decode_token(token)
        scopes = payload.get("scopes", [])
        if required not in scopes:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient scope")
        return payload
    return _dep
