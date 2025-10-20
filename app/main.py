from fastapi import FastAPI
from app.api import router_root, router_auth, router_transactions, router_banks, router_banks_admin, router_microfinances_admin, router_admin_supervision, router_microfinances, router_payouts
import asyncio
from app.workers.retry_worker import run_retry_loop
from fastapi.middleware.cors import CORSMiddleware
from app.workers.retry_worker import run_retry_loop
from app.api import router_balance

from app.middleware.enforce_https import EnforceHTTPSMiddleware
from app.db.session import engine
from app.db.boot_patches import apply_boot_patches



apply_boot_patches(engine)

app = FastAPI(title="Microfinance Middleware")

# Autorise le front en dev (Vite tourne sur 5173)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(EnforceHTTPSMiddleware)
app.include_router(router_root.router)
app.include_router(router_auth.router)
app.include_router(router_banks.router)
app.include_router(router_transactions.router)
app.include_router(router_banks_admin.router)
app.include_router(router_microfinances_admin.router)
app.include_router(router_admin_supervision.router)
app.include_router(router_payouts.router)
app.include_router(router_balance.router)  


@app.on_event("startup")
async def _startup():
    asyncio.create_task(run_retry_loop())
