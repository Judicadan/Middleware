import ssl
from email.message import EmailMessage
from typing import Optional
import httpx
from app.config import settings

def _send_email(to_email: str, subject: str, body: str) -> bool:
    if not settings.smtp_host or not settings.smtp_sender:
        return False
    try:
        import smtplib
        ctx = ssl.create_default_context()
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            if settings.smtp_starttls:
                server.starttls(context=ctx)
            if settings.smtp_user and settings.smtp_password:
                server.login(settings.smtp_user, settings.smtp_password)
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = settings.smtp_sender
            msg["To"] = to_email
            msg.set_content(body)
            server.send_message(msg)
        return True
    except Exception:
        return False

def _send_webhook(url: str, payload: dict) -> bool:
    try:
        with httpx.Client(timeout=10) as client:
            r = client.post(url, json=payload)
            return r.status_code in (200, 201, 202)
    except Exception:
        return False

def notify_mfi_unavailable(*, tx_id: str, mfi_name: Optional[str], contact_email: Optional[str], contact_webhook: Optional[str]) -> None:
    payload = {
        "event": "mfi_api_unavailable",
        "tx_id": tx_id,
        "mfi_name": mfi_name,
        "status": "FAILED",
        "message": "Indisponibilité API MFI après retries (TTL atteint).",
    }
    sent = False
    if contact_webhook:
        sent = _send_webhook(contact_webhook, payload)
    if not sent and contact_email:
        _send_email(
            contact_email,
            subject=f"[Middleware] Indisponibilité API MFI — tx {tx_id}",
            body=(
                f"Bonjour,\n\n"
                f"L'API de votre institution (« {mfi_name} ») est indisponible.\n"
                f"La transaction {tx_id} a échoué définitivement après les tentatives prévues.\n\n"
                f"-- Middleware\n"
            ),
        )

def notify_bank_failure(*, tx_id: str, bank_name: Optional[str], contact_email: Optional[str], contact_webhook: Optional[str]) -> None:
    payload = {
        "event": "bank_tx_failed",
        "tx_id": tx_id,
        "bank_name": bank_name,
        "status": "FAILED",
        "message": "La transaction a échoué définitivement après les tentatives prévues (TTL atteint).",
    }
    sent = False
    if contact_webhook:
        sent = _send_webhook(contact_webhook, payload)
    if not sent and contact_email:
        _send_email(
            contact_email,
            subject=f"[Middleware] Statut final — tx {tx_id} : ÉCHEC",
            body=(
                f"Bonjour,\n\n"
                f"La transaction {tx_id} de « {bank_name or 'Bank'} » a échoué définitivement "
                f"après les tentatives prévues. Les données sensibles ont été supprimées.\n\n"
                f"-- Middleware\n"
            ),
        )
