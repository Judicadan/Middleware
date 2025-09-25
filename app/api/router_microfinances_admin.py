# app/api/router_microfinances_admin.py
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
import secrets, re
from pydantic import BaseModel, AnyHttpUrl

from app.db.session import get_db
from app.models.microfinance import Microfinance
from app.schemas.microfinances import MicrofinanceCreate, MicrofinanceUpdate, MicrofinanceOut
from app.security.oauth2 import require_scope

router = APIRouter(prefix="/admin/mfis", tags=["admin-mfis"])

# --- Réponse de création : inclut les secrets UNE SEULE FOIS ---
class MicrofinanceCreated(BaseModel):
    id: int
    name: str
    api_base_url: AnyHttpUrl
    expected_format: str
    soap_action: str | None = None
    is_active: bool
    # visibles normalement
    client_id: str | None = None
    hmac_key_id: str | None = None
    # montrés UNE seule fois
    client_secret: str | None = None
    hmac_secret: str | None = None

def _slugify(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "mfi"

def _gen_secret() -> str:
    return secrets.token_urlsafe(32)

@router.post(
    "/",
    response_model=MicrofinanceCreated,
    dependencies=[Depends(require_scope("admin:write"))],
)
def create_mfi(body: MicrofinanceCreate, db: Session = Depends(get_db)):
    exists = db.query(Microfinance).filter(Microfinance.name.ilike(body.name)).one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="Microfinance name already exists")

    # Génère les identifiants et HMAC (même logique que Bank)
    new_client_id = f"{_slugify(body.name)}-{secrets.token_hex(4)}"
    new_client_secret = _gen_secret()
    new_hmac_key_id = "k1"
    new_hmac_secret = _gen_secret()

    mfi = Microfinance(
        name=body.name,
        api_base_url=str(body.api_base_url),
        expected_format=body.expected_format,
        is_active=body.is_active,
        soap_action=getattr(body, "soap_action", None),
    )

    # Persistance si colonnes présentes (non cassant si absentes)
    if hasattr(Microfinance, "client_id"):
        setattr(mfi, "client_id", new_client_id)

    # secret en clair ou hash selon modèle dispo (comme pour Bank)
    if hasattr(Microfinance, "client_secret_hash"):
        # tu peux réutiliser un hasher existant si tu en as un (ex: app.security.hashing.hash_secret)
        try:
            from app.security.hashing import hash_secret
            setattr(mfi, "client_secret_hash", hash_secret(new_client_secret))
        except Exception:
            # fallback si pas de hasher
            setattr(mfi, "client_secret_hash", new_client_secret)
    elif hasattr(Microfinance, "client_secret"):
        setattr(mfi, "client_secret", new_client_secret)

    if hasattr(Microfinance, "hmac_key_id"):
        setattr(mfi, "hmac_key_id", new_hmac_key_id)
    if hasattr(Microfinance, "hmac_secret"):
        setattr(mfi, "hmac_secret", new_hmac_secret)
    if hasattr(Microfinance, "hmac_prev_key_id"):
        setattr(mfi, "hmac_prev_key_id", None)
    if hasattr(Microfinance, "hmac_secret_prev"):
        setattr(mfi, "hmac_secret_prev", None)

    db.add(mfi)
    db.commit()
    db.refresh(mfi)

    return MicrofinanceCreated(
        id=mfi.id,
        name=mfi.name,
        api_base_url=mfi.api_base_url,
        expected_format=mfi.expected_format,
        soap_action=mfi.soap_action,
        is_active=mfi.is_active,
        client_id=getattr(mfi, "client_id", new_client_id),
        client_secret=new_client_secret,      # ⚠️ montré une seule fois
        hmac_key_id=getattr(mfi, "hmac_key_id", new_hmac_key_id),
        hmac_secret=new_hmac_secret,          # ⚠️ montré une seule fois
    )

@router.get("/", response_model=List[MicrofinanceOut], dependencies=[Depends(require_scope("admin:read"))])
def list_mfis(
    db: Session = Depends(get_db),
    q: Optional[str] = Query(None, description="filtre sur le nom (ilike)"),
    only_active: bool = Query(False),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    qs = db.query(Microfinance)
    if q:
        qs = qs.filter(Microfinance.name.ilike(f"%{q}%"))
    if only_active:
        qs = qs.filter(Microfinance.is_active == True)
    return qs.order_by(Microfinance.id.desc()).offset(offset).limit(limit).all()

@router.get("/{mfi_id}", response_model=MicrofinanceOut, dependencies=[Depends(require_scope("admin:read"))])
def get_mfi(mfi_id: int, db: Session = Depends(get_db)):
    mfi = db.query(Microfinance).get(mfi_id)
    if not mfi:
        raise HTTPException(status_code=404, detail="Not found")
    return mfi

@router.patch("/{mfi_id}", response_model=MicrofinanceOut, dependencies=[Depends(require_scope("admin:write"))])
def update_mfi(mfi_id: int, body: MicrofinanceUpdate, db: Session = Depends(get_db)):
    mfi = db.query(Microfinance).get(mfi_id)
    if not mfi:
        raise HTTPException(status_code=404, detail="Not found")

    if body.name and body.name.lower() != mfi.name.lower():
        dup = db.query(Microfinance).filter(Microfinance.name.ilike(body.name)).one_or_none()
        if dup:
            raise HTTPException(status_code=409, detail="Microfinance name already exists")

    for field, value in body.model_dump(exclude_unset=True).items():
        if field in ("api_base_url",) and value is not None:
            setattr(mfi, field, str(value))
        else:
            setattr(mfi, field, value)

    db.commit()
    db.refresh(mfi)
    return mfi

@router.post("/{mfi_id}/rotate-hmac",
             dependencies=[Depends(require_scope("admin:write"))])
@router.post("/{mfi_id}/rotate-hmac/",
             dependencies=[Depends(require_scope("admin:write"))])
def rotate_hmac_mfi(
    mfi_id: int,
    key_id: str | None = Query(None, min_length=1, description="Identifiant de clé HMAC; auto-généré si omis"),
    db: Session = Depends(get_db),
):
    mfi = db.query(Microfinance).get(mfi_id)
    if not mfi:
        raise HTTPException(status_code=404, detail="MFI not found")

    # Sécurité : on ne casse pas si les colonnes n'existent pas encore
    if not (hasattr(Microfinance, "hmac_key_id") and hasattr(Microfinance, "hmac_secret")):
        raise HTTPException(
            status_code=501,
            detail="Rotation HMAC non supportée: colonnes absentes sur Microfinance. Ajoute les colonnes hmac_key_id/hmac_secret (+ prev) via migration."
        )

    new_key_id = key_id or f"k{secrets.token_hex(2)}"
    new_secret = secrets.token_urlsafe(32)

    # Conserver l'ancienne paire si colonnes présentes
    if hasattr(Microfinance, "hmac_prev_key_id"):
        setattr(mfi, "hmac_prev_key_id", getattr(mfi, "hmac_key_id", None))
    if hasattr(Microfinance, "hmac_secret_prev"):
        setattr(mfi, "hmac_secret_prev", getattr(mfi, "hmac_secret", None))

    setattr(mfi, "hmac_key_id", new_key_id)
    setattr(mfi, "hmac_secret", new_secret)

    db.commit()
    db.refresh(mfi)

    return {
        # facultatif si la colonne existe; sinon on renvoie la name pour info
        "client_id": getattr(mfi, "client_id", None),
        "mfi_name": mfi.name,
        "active_key": {"id": getattr(mfi, "hmac_key_id", new_key_id), "secret": new_secret},
        "prev_key": {
            "id": getattr(mfi, "hmac_prev_key_id", None) if hasattr(Microfinance, "hmac_prev_key_id") else None,
            "secret": getattr(mfi, "hmac_secret_prev", None) if hasattr(Microfinance, "hmac_secret_prev") else None,
        },
    }



@router.delete("/{mfi_id}", status_code=204, dependencies=[Depends(require_scope("admin:write"))])
def delete_mfi(mfi_id: int, db: Session = Depends(get_db)):
    mfi = db.query(Microfinance).get(mfi_id)
    if not mfi:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(mfi)
    db.commit()
    return
