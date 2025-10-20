# app/api/router_balance.py
from fastapi import APIRouter, Depends, Request, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from typing import List, Literal
import uuid

from app.config import settings
from app.db.session import get_db
from app.models.bank import Bank
from app.models.microfinance import Microfinance
from app.security.oauth2 import require_scope, oauth2_scheme
from app.security.signatures import verify_incoming_request
from app.services.transmitter import send_balance_query
from app.services.webhooks import notify_bank_status

router = APIRouter(prefix="/balance", tags=["balance"])

# -------- Entrée (motif facultatif, type de compte OBLIGATOIRE) --------
class BalanceQueryIn(BaseModel):
    firstName: str = Field(..., min_length=1, max_length=120)
    lastName: str = Field(..., min_length=1, max_length=120)
    mfiName: str = Field(..., min_length=2, max_length=120)
    accountType: Literal["EPARGNE", "CREDIT"] = Field(..., description="Type de compte demandé")
    motif: str | None = Field(None, max_length=255)

# -------- Sortie (FR, un seul compte max dans la liste) --------
class CompteEpargne(BaseModel):
    type_compte: str = "EPARGNE"
    solde: float
    devise: str = "XOF"
    tx_id: str

class CompteCredit(BaseModel):
    type_compte: str = "CREDIT"
    montant_total_emprunte: float
    montant_restant_a_payer: float
    devise: str = "XOF"
    tx_id: str

class BalanceReply(BaseModel):
    tx_id: str
    comptes: List[dict]  # un seul élément au maximum

@router.post(
    "/", 
    response_model=BalanceReply, 
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_scope("tx:write"))]
)
async def balance_lookup(
    request: Request,
    payload: BalanceQueryIn,
    db: Session = Depends(get_db),
    token: str = Depends(oauth2_scheme),
):
    # --- 0) HMAC (banque -> middleware) identique à /transactions
    h_client = settings.signature_header_client_id
    client_id_hdr = request.headers.get(h_client)
    body_bytes = await request.body()
    _client_id, _body_sha, _used_key_id = verify_incoming_request(
        bank=db.query(Bank).filter(Bank.client_id == client_id_hdr, Bank.is_active == True).one_or_none(),
        method=request.method,
        path=request.url.path,
        headers=request.headers,
        body=body_bytes,
    )

    # --- 1) JWT et binding token↔HMAC
    try:
        decoded = jwt.decode(token, settings.app_secret_key, algorithms=["HS256"])
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    bank_id = decoded.get("bank_id")
    bank = db.query(Bank).filter(Bank.id == bank_id, Bank.is_active == True).one_or_none()
    if not bank or bank.client_id != client_id_hdr:
        raise HTTPException(status_code=401, detail="Token/Signature bank mismatch")

    # --- 2) MFI
    mfi = db.query(Microfinance).filter(
        Microfinance.name == payload.mfiName,
        Microfinance.is_active == True
    ).one_or_none()
    if not mfi:
        raise HTTPException(status_code=404, detail="Microfinance not found or inactive")

    # --- 3) Appel direct MFI (pas de retry ici)
    req_id = uuid.uuid4().hex
    result = await send_balance_query(
        inst=mfi,
        first_name=payload.firstName,
        last_name=payload.lastName,
        motif=payload.motif,
        request_id=req_id,
        account_type=payload.accountType,   # ← IMPOSE le filtrage
    )

    if result is None:
        # Échec – notifier la banque si webhook
        await notify_bank_status(
            bank,
            tx_id=req_id,
            source=bank.name,
            target=mfi.name,
            status="FAILED",
            reason="Indisponibilité du système destinataire",
        )
        raise HTTPException(status_code=503, detail="MFI unavailable")

    # --- 4) Notif info OK
    await notify_bank_status(
        bank,
        tx_id=req_id,
        source=bank.name,
        target=mfi.name,
        status="SENT_OK",
    )

    # --- 5) Mapping STRICT vers FR — un seul compte selon accountType ---
    comptes: list[dict] = []

    if payload.accountType == "EPARGNE":
        savings = result.get("savings")
        if savings:
            comptes.append({
                "type_compte": "EPARGNE",
                "solde": float(savings.get("balance", 0)),
                "devise": (savings.get("currency") or "XOF"),
                "tx_id": req_id,
            })

    elif payload.accountType == "CREDIT":
        credit = result.get("credit")
        if credit:
            comptes.append({
                "type_compte": "CREDIT",
                "montant_total_emprunte": float(credit.get("principalPlusInterest", 0)),
                "montant_restant_a_payer": float(credit.get("outstanding", 0)),
                "devise": (credit.get("currency") or "XOF"),
                "tx_id": req_id,
            })

    # NB: si la MFI ne renvoie rien pour le type demandé, on répond 200 avec liste vide
    # pour ne RIEN casser côté appelant. (Tu peux décider plus tard d'envoyer 404.)

    return BalanceReply(tx_id=req_id, comptes=comptes)
