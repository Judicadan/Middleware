# app/middleware/enforce_https.py
import os
import logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from starlette.types import ASGIApp
from typing import Optional

log = logging.getLogger("enforce_https")

class EnforceHTTPSMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)
        # On lit l'ENV AU DÉMARRAGE (et pas à chaque requête)
        self.enabled = os.getenv("ENFORCE_HTTPS", "false").lower() in ("1", "true", "yes")
        if self.enabled:
            log.info("[HTTPS] ENFORCE_HTTPS=ON (les requêtes HTTP seront refusées)")
        else:
            log.info("[HTTPS] ENFORCE_HTTPS=OFF (aucun blocage)")

    async def dispatch(self, request, call_next):
        if not self.enabled:
            return await call_next(request)

        # 1) RFC 7239 "Forwarded: ...; proto=https"
        proto: Optional[str] = None
        fwd = request.headers.get("forwarded")
        if fwd:
            # Exemple: Forwarded: for=1.2.3.4;proto=http;host=example.com
            parts = [p.strip() for p in fwd.split(";")]
            for p in parts:
                if "=" in p:
                    k, v = p.split("=", 1)
                    if k.lower() == "proto":
                        proto = v.strip().strip('"').lower()
                        break

        # 2) Classique "X-Forwarded-Proto: https"
        if not proto:
            xfp = request.headers.get("x-forwarded-proto")
            if xfp:
                proto = xfp.split(",")[0].strip().lower()  # si plusieurs valeurs

        # 3) Fallback (local)
        if not proto:
            proto = "https" if request.url.scheme == "https" else "http"

        # log.debug(f"[HTTPS] proto vu={proto} path={request.url.path}")

        if proto != "https":
            return JSONResponse({"detail": "HTTPS requis"}, status_code=403)

        return await call_next(request)
