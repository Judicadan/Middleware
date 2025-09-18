from fastapi import APIRouter

router = APIRouter(tags=["root"])

@router.get("/health")
def health():
    return {"status": "ok"}

@router.get("/version")
def version():
    return {"name": "MicrofinanceMiddleware", "version": "0.1.0"}
