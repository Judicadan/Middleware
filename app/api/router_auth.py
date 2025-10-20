# app/api/router_auth.py
from fastapi import APIRouter, Form, HTTPException, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.bank import Bank
from app.config import settings
from app.security.oauth2 import create_access_token   # <-- utilise ta fabrique
from jose import jwt
from app.security.hashing import verify_password
from datetime import datetime, timedelta
import hmac

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/token")
def token(
    client_id: str = Form(...),
    client_secret: str = Form(...),
    db: Session = Depends(get_db),
):
    bank = db.query(Bank).filter(Bank.client_id == client_id, Bank.is_active == True).one_or_none()
    if not bank:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    ok = False
    # 1) Préfère le hash s'il existe
    if getattr(bank, "client_secret_hash", None):
        ok = verify_password(client_secret, bank.client_secret_hash)
    # 2) Fallback si colonne "client_secret" en clair existe
    elif getattr(bank, "client_secret", None):
        ok = hmac.compare_digest(bank.client_secret, client_secret)

    if not ok:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token_str = create_access_token(
        sub=bank.client_id,
        scopes=["tx:write"],
        extra={"bank_id": bank.id, "bank_name": bank.name},
    )
    return {"access_token": token_str, "token_type": "bearer", "expires_in": settings.token_expire_seconds}


@router.post("/admin-token")
def admin_token(admin_secret: str = Form(...)):
    if not settings.admin_secret or not hmac.compare_digest(admin_secret, settings.admin_secret):
        raise HTTPException(status_code=401, detail="Invalid admin secret")
    token_str = create_access_token(sub="admin", scopes=["admin:read","admin:write"])
    return {"access_token": token_str, "token_type": "bearer", "expires_in": settings.token_expire_seconds}


@router.post("/admin-login")
def admin_login(password: str = Form(...)):
    ok = False
    if settings.admin_password_hash:
        from app.security.hashing import verify_password
        try:
            ok = verify_password(password, settings.admin_password_hash)
        except Exception:
            ok = False
    if not ok and settings.admin_secret:
        import hmac
        ok = hmac.compare_digest(password, settings.admin_secret)
    if not ok:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    from app.security.oauth2 import create_access_token
    token = create_access_token(sub="admin", scopes=["admin:read","admin:write"])
    return {"access_token": token, "token_type": "bearer", "expires_in": 3600}


