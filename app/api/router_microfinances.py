from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.security.oauth2 import require_scope, oauth2_scheme
from app.db.session import get_db
from app.models.microfinance import Microfinance
from app.schemas.microfinances import MicrofinanceCreate, MicrofinanceOut

router = APIRouter(prefix="/microfinances", tags=["admin-microfinances"])

@router.post("/", response_model=MicrofinanceOut, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(oauth2_scheme), Depends(require_scope("admin:write"))])
def create_microfinance(payload: MicrofinanceCreate, db: Session = Depends(get_db)):
    exists = db.query(Microfinance).filter(func.lower(Microfinance.name) == payload.name.lower()).one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="Microfinance already exists")
    mfi = Microfinance(
        name=payload.name,
        api_base_url=str(payload.api_base_url),
        expected_format=payload.expected_format,
        soap_action=payload.soap_action,
        is_active=payload.is_active,
    )
    db.add(mfi); db.commit(); db.refresh(mfi)
    return mfi

@router.get("/", response_model=list[MicrofinanceOut],
            dependencies=[Depends(oauth2_scheme), Depends(require_scope("admin:read"))])
def list_microfinances(
    db: Session = Depends(get_db),
    q: str | None = Query(None, description="filtre par nom (contient)"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    query = db.query(Microfinance)
    if q:
        query = query.filter(func.lower(Microfinance.name).contains(q.lower()))
    rows = query.order_by(Microfinance.id.desc()).offset(offset).limit(limit).all()
    return rows
