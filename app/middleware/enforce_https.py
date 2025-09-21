# app/middleware/enforce_https.py
import os
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

class EnforceHTTPSMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        # N’active le blocage que si ENFORCE_HTTPS=true|1|yes
        if os.getenv("ENFORCE_HTTPS", "false").lower() in ("1", "true", "yes"):
            # Derrière un proxy (Render / Nginx), on regarde l’en-tête normalisé
            proto = request.headers.get("x-forwarded-proto")
            if not proto:
                # fallback local – FastAPI connaît le schéma de l’URL
                proto = "https" if request.url.scheme == "https" else "http"
            if proto != "https":
                return JSONResponse({"detail": "HTTPS requis"}, status_code=403)
        return await call_next(request)
