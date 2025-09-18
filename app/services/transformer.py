# app/services/transformer.py
import json, uuid
from typing import Tuple
from fastapi import Request, HTTPException
from xml.etree import ElementTree as ET
from app.schemas.transactions import NormalizedTransaction

# Champs obligatoires attendus côté banque (noms "externes")
REQUIRED_EXTERNAL = ("firstName", "lastName", "mfiName", "amount", "currency", "transactionId")

def _find_text(root: ET.Element, *tags):
    for t in tags:
        el = root.find(f".//{t}")
        if el is not None and el.text and el.text.strip():
            return el.text.strip()
    return None

def _get_json(d: dict, *keys):
    """Retourne la première valeur trouvée parmi keys, en testant aussi la variante snake_case."""
    def to_snake(k: str) -> str:
        # "transactionId" -> "transaction_id"
        out = []
        for ch in k:
            if ch.isupper():
                out.append("_")
                out.append(ch.lower())
            else:
                out.append(ch)
        s = "".join(out)
        return s if "_" in s else s
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
        sk = to_snake(k)
        if sk in d and d[sk] not in (None, ""):
            return d[sk]
    return None

def normalize_from_body(ctype: str, body_bytes: bytes) -> Tuple[str, NormalizedTransaction, dict]:
    """
    Normalise à partir d'un content-type (déjà nettoyé) et des bytes du corps.
    Retourne (tx_id, normalized, raw_pack).
    """
    body_text = body_bytes.decode("utf-8", errors="replace")

    values = {}
    if ctype.endswith("+json") or ctype == "application/json":
        try:
            data = json.loads(body_text)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON")
        values = {
            "first_name":     _get_json(data, "firstName"),
            "last_name":      _get_json(data, "lastName"),
            "mfi_name":       _get_json(data, "mfiName"),
            "amount":         _get_json(data, "amount"),
            "currency":       _get_json(data, "currency"),
            "external_tx_id": _get_json(data, "transactionId", "txId"),
        }

    elif ctype in ("application/xml", "text/xml") or ctype.endswith("+xml") or "soap" in ctype:
        try:
            root = ET.fromstring(body_text)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid XML/SOAP")
        body_el = root.find(".//{*}Body") or root
        values = {
            "first_name":     _find_text(body_el, "firstName", "first_name"),
            "last_name":      _find_text(body_el, "lastName", "last_name"),
            "mfi_name":       _find_text(body_el, "mfiName", "mfi_name"),
            "amount":         _find_text(body_el, "amount"),
            "currency":       _find_text(body_el, "currency"),
            "external_tx_id": _find_text(body_el, "transactionId", "transaction_id", "txId"),
        }
    else:
        raise HTTPException(status_code=415, detail="Unsupported Content-Type. Use JSON or XML/SOAP.")

    # Cast de amount si fourni en string
    if values.get("amount") is not None and not isinstance(values["amount"], (int, float)):
        try:
            values["amount"] = float(values["amount"])
        except Exception:
            raise HTTPException(status_code=422, detail="amount must be a number")

    # Vérification explicite des requis (avant Pydantic pour un message plus clair)
    mapping_required_norm = {
        "first_name": "firstName",
        "last_name": "lastName",
        "mfi_name": "mfiName",
        "amount": "amount",
        "currency": "currency",
        "external_tx_id": "transactionId",
    }
    missing = [ext for norm, ext in mapping_required_norm.items() if not values.get(norm)]
    if missing:
        raise HTTPException(status_code=422, detail={"missing": missing})

    # Validation finale Pydantic (types/longueurs, uppercase de currency via validator)
    normalized = NormalizedTransaction(**values)

    tx_id = uuid.uuid4().hex
    raw_pack = {"content_type": ctype, "body": body_text}
    return tx_id, normalized, raw_pack

async def normalize_from_request(request: Request) -> Tuple[str, NormalizedTransaction, dict]:
    """
    Variante pratique quand on a l'objet Request :
    lit le body une seule fois puis délègue à normalize_from_body.
    """
    ctype = (request.headers.get("content-type") or "").split(";")[0].lower()
    body_bytes = await request.body()
    return normalize_from_body(ctype, body_bytes)
