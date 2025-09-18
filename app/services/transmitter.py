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
        # corps XML simple <transaction>...</transaction>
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
        # SOAP 1.1 style simple ; si soap_action défini, on l'envoie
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
        
        #http://www.w3.org/2003/05/soap-envelope pour le soap 1.2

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
        # format inconnu déclaré côté MFI
        return False
