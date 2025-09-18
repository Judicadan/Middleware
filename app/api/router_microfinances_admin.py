from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.microfinance import Microfinance
from app.schemas.microfinances import MicrofinanceCreate, MicrofinanceUpdate, MicrofinanceOut
from app.security.oauth2 import require_scope

router = APIRouter(prefix="/admin/mfis", tags=["admin:mfis"])

@router.post("/", response_model=MicrofinanceOut, dependencies=[Depends(require_scope("admin:write"))])
def create_mfi(body: MicrofinanceCreate, db: Session = Depends(get_db)):
    exists = db.query(Microfinance).filter(Microfinance.name.ilike(body.name)).one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="Microfinance name already exists")
    mfi = Microfinance(
        name=body.name,
        api_base_url=str(body.api_base_url),
        expected_format=body.expected_format,
        is_active=body.is_active,
    )
    db.add(mfi)
    db.commit()
    db.refresh(mfi)
    return mfi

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

@router.delete("/{mfi_id}", status_code=204, dependencies=[Depends(require_scope("admin:write"))])
def delete_mfi(mfi_id: int, db: Session = Depends(get_db)):
    mfi = db.query(Microfinance).get(mfi_id)
    if not mfi:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(mfi)
    db.commit()
    return
