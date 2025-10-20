# app/services/transmitter.py
import httpx
from xml.sax.saxutils import escape
from app.models.microfinance import Microfinance
from app.schemas.transactions import NormalizedTransaction

async def send_to_mfi(inst: Microfinance, tx: NormalizedTransaction) -> bool:
    fmt = (inst.expected_format or "JSON").upper()

    if fmt == "JSON":
        payload = {
            "firstName": tx.first_name,
            "lastName": tx.last_name,
            "amount": tx.amount,
            "currency": tx.currency,
            "transactionId": tx.external_tx_id,
        }
        headers = {"Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.post(inst.api_base_url, json=payload, headers=headers)
                return r.status_code in (200, 201, 202)
        except Exception:
            return False

    elif fmt == "XML":
        def x(s: str) -> str: return escape(str(s)) if s is not None else ""
        xml_body = (
            f"<transaction>"
            f"<firstName>{x(tx.first_name)}</firstName>"
            f"<lastName>{x(tx.last_name)}</lastName>"
            f"<amount>{x(tx.amount)}</amount>"
            f"<currency>{x(tx.currency)}</currency>"
            f"<transactionId>{x(tx.external_tx_id)}</transactionId>"
            f"</transaction>"
        )
        headers = {"Content-Type": "application/xml; charset=utf-8"}
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.post(inst.api_base_url, content=xml_body.encode("utf-8"), headers=headers)
                return r.status_code in (200, 201, 202)
        except Exception:
            return False

    elif fmt == "SOAP":
        def x(s: str) -> str: return escape(str(s)) if s is not None else ""
        soap_envelope = f"""<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"> 
  <soap:Body>
    <SubmitTransaction>
      <firstName>{x(tx.first_name)}</firstName>
      <lastName>{x(tx.last_name)}</lastName>
      <amount>{x(tx.amount)}</amount>
      <currency>{x(tx.currency)}</currency>
      <transactionId>{x(tx.external_tx_id)}</transactionId>
    </SubmitTransaction>
  </soap:Body>
</soap:Envelope>"""
        headers = {"Content-Type": "text/xml; charset=utf-8"}
        if inst.soap_action:
            headers["SOAPAction"] = inst.soap_action
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.post(inst.api_base_url, content=soap_envelope.encode("utf-8"), headers=headers)
                return r.status_code in (200, 201, 202)
        except Exception:
            return False

    else:
        return False


# --- REQUÊTE SOLDE (banque -> MFI), avec filtrage imposé ---
async def send_balance_query(
    inst: Microfinance,
    first_name: str,
    last_name: str,
    motif: str | None,
    request_id: str,
    account_type: str,           # "EPARGNE" | "CREDIT" (obligatoire côté route)
) -> dict | None:
    """
    Retourne un dict INTERMÉDIAIRE avec **un seul** des deux blocs:
      - {"savings": {...}, "credit": None}  si EPARGNE
      - {"savings": None, "credit": {...}}  si CREDIT
    Les clés internes:
      savings: {"balance": <float>, "currency": "XOF"}
      credit:  {"principalPlusInterest": <float>, "outstanding": <float>, "currency": "XOF"}
    """
    fmt = (inst.expected_format or "JSON").upper()
    url = inst.api_base_url.rstrip("/") + "/balance"

    try:
        if fmt == "JSON":
            payload = {
                "firstName": first_name,
                "lastName": last_name,
                "requestId": request_id,
                "accountType": account_type,   # ← filtrage demandé
            }
            if motif:
                payload["motif"] = motif

            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.post(url, json=payload, headers={"Content-Type": "application/json"})
            if r.status_code not in (200, 201, 202):
                return None
            data = r.json()

            # 1) Si la MFI renvoie au format FR (liste "comptes"), on remappe.
            if isinstance(data, dict) and "comptes" in data:
                savings = credit = None
                for c in data.get("comptes", []):
                    if c.get("type_compte") == "EPARGNE":
                        savings = {
                            "balance": c.get("solde"),
                            "currency": c.get("devise") or "XOF",
                        }
                    elif c.get("type_compte") == "CREDIT":
                        credit = {
                            "principalPlusInterest": c.get("montant_total_emprunte"),
                            "outstanding": c.get("montant_restant_a_payer"),
                            "currency": c.get("devise") or "XOF",
                        }
                # Filtrage côté middleware (même si la MFI renvoie deux blocs)
                return {"savings": savings, "credit": None} if account_type == "EPARGNE" else {"savings": None, "credit": credit}

            # 2) Sinon, format technique {"savings": {...}, "credit": {...}}
            savings = data.get("savings")
            credit = data.get("credit")
            return {"savings": savings, "credit": None} if account_type == "EPARGNE" else {"savings": None, "credit": credit}

        elif fmt == "XML":
            def x(s): return escape(str(s)) if s is not None else ""
            xml_body = (
                f"<balanceRequest>"
                f"<firstName>{x(first_name)}</firstName>"
                f"<lastName>{x(last_name)}</lastName>"
                f"<requestId>{x(request_id)}</requestId>"
                f"<accountType>{x(account_type)}</accountType>"
                f"{f'<motif>{x(motif)}</motif>' if motif else ''}"
                f"</balanceRequest>"
            )
            headers = {"Content-Type": "application/xml; charset=utf-8"}
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.post(url, content=xml_body.encode("utf-8"), headers=headers)
            if r.status_code not in (200, 201, 202):
                return None
            # Hypothèse de réponse JSON simple
            try:
                data = r.json()
            except Exception:
                return None
            savings = data.get("savings")
            credit = data.get("credit")
            return {"savings": savings, "credit": None} if account_type == "EPARGNE" else {"savings": None, "credit": credit}

        elif fmt == "SOAP":
            def x(s): return escape(str(s)) if s is not None else ""
            soap_envelope = f"""<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"> 
  <soap:Body>
    <GetBalance>
      <firstName>{x(first_name)}</firstName>
      <lastName>{x(last_name)}</lastName>
      <requestId>{x(request_id)}</requestId>
      <accountType>{x(account_type)}</accountType>
      {f"<motif>{x(motif)}</motif>" if motif else ""}
    </GetBalance>
  </soap:Body>
</soap:Envelope>"""
            headers = {"Content-Type": "text/xml; charset=utf-8"}
            if inst.soap_action:
                headers["SOAPAction"] = inst.soap_action
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.post(url, content=soap_envelope.encode("utf-8"), headers=headers)
            if r.status_code not in (200, 201, 202):
                return None
            try:
                data = r.json()
            except Exception:
                return None
            savings = data.get("savings")
            credit = data.get("credit")
            return {"savings": savings, "credit": None} if account_type == "EPARGNE" else {"savings": None, "credit": credit}

        else:
            return None
    except Exception:
        return None
