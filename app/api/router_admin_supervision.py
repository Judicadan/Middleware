# app/api/router_admin_supervision.py
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timedelta

from app.security.oauth2 import require_scope, oauth2_scheme
from app.db.session import get_db
from app.models.transaction_log import TransactionLog, TxStatus
from fastapi.responses import StreamingResponse
from app.config import settings
from app.db.session import engine
import io, csv
from sqlalchemy import func
from datetime import datetime, timedelta
from fastapi import Depends
from app.db.session import get_db
from app.security.oauth2 import require_scope, oauth2_scheme
from app.models.transaction_log import TransactionLog, TxStatus
from sqlalchemy.orm import Session
from typing import Literal
from datetime import datetime, timedelta
from sqlalchemy import func
from sqlalchemy.orm import Session




router = APIRouter(prefix="/admin", tags=["admin-supervision"])

def _since_dt(since_days: int | None) -> datetime | None:
    if since_days and since_days > 0:
        return datetime.utcnow() - timedelta(days=since_days)
    return None

@router.get("/logs",
            dependencies=[Depends(oauth2_scheme), Depends(require_scope("admin:read"))])
def list_logs(
    db: Session = Depends(get_db),
    source: str | None = Query(None, description="banque (source) exact"),
    target: str | None = Query(None, description="microfinance (target) exact"),
    status: TxStatus | None = Query(None),
    since_days: int | None = Query(None, ge=1, le=365),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    q = db.query(TransactionLog)
    if source:
        q = q.filter(TransactionLog.source == source)
    if target:
        q = q.filter(TransactionLog.target == target)
    if status:
        q = q.filter(TransactionLog.status == status)
    dt = _since_dt(since_days)
    if dt:
        q = q.filter(TransactionLog.created_at >= dt)
    rows = q.order_by(TransactionLog.id.desc()).offset(offset).limit(limit).all()
    return [
        {
            "tx_id": r.tx_id,
            "source": r.source,
            "target": r.target,
            "status": r.status,
            "created_at": r.created_at,
            "updated_at": r.updated_at,
            "body_sha256": r.body_sha256,
            "sig_key_id": r.sig_key_id,
        }
        for r in rows
    ]

@router.get("/logs/{tx_id}",
            dependencies=[Depends(oauth2_scheme), Depends(require_scope("admin:read"))])
def get_log(tx_id: str, db: Session = Depends(get_db)):
    r = db.query(TransactionLog).filter(TransactionLog.tx_id == tx_id).one_or_none()
    if not r:
        raise HTTPException(status_code=404, detail="Not found")
    return {
        "tx_id": r.tx_id,
        "source": r.source,
        "target": r.target,
        "status": r.status,
        "created_at": r.created_at,
        "updated_at": r.updated_at,
        "body_sha256": r.body_sha256,
        "sig_key_id": r.sig_key_id,
    }

@router.delete("/logs/purge",
               dependencies=[Depends(oauth2_scheme), Depends(require_scope("admin:write"))])
def purge_logs(
    older_than_days: int = Query(..., ge=1, le=365),
    statuses: list[TxStatus] | None = Query(None, description="Ex: ?statuses=FAILED&statuses=RETRYING"),
    db: Session = Depends(get_db),
):
    cutoff = datetime.utcnow() - timedelta(days=older_than_days)
    q = db.query(TransactionLog).filter(TransactionLog.created_at < cutoff)
    if statuses:
        q = q.filter(TransactionLog.status.in_(statuses))
    deleted = q.delete(synchronize_session=False)
    db.commit()
    return {"deleted": deleted, "older_than_days": older_than_days, "statuses": [s for s in (statuses or [])]}


@router.get("/stats",
            dependencies=[Depends(oauth2_scheme), Depends(require_scope("admin:read"))])
def stats(
    db: Session = Depends(get_db),
    since_days: int | None = Query(None, ge=1, le=365),
    by: str | None = Query(None, pattern="^(source|target)?$"),
):
    q = db.query(TransactionLog)
    dt = _since_dt(since_days)
    if dt:
        q = q.filter(TransactionLog.created_at >= dt)

    base = db.query(
        TransactionLog.status,
        func.count().label("count")
    )
    if dt:
        base = base.filter(TransactionLog.created_at >= dt)

    if by == "source":
        res = db.query(TransactionLog.source, TransactionLog.status, func.count().label("count"))
        if dt:
            res = res.filter(TransactionLog.created_at >= dt)
        res = res.group_by(TransactionLog.source, TransactionLog.status).all()
        out = {}
        for s, st, c in res:
            out.setdefault(s, {})[st] = c
        return {"group_by": "source", "since_days": since_days, "data": out}

    if by == "target":
        res = db.query(TransactionLog.target, TransactionLog.status, func.count().label("count"))
        if dt:
            res = res.filter(TransactionLog.created_at >= dt)
        res = res.group_by(TransactionLog.target, TransactionLog.status).all()
        out = {}
        for t, st, c in res:
            out.setdefault(t, {})[st] = c
        return {"group_by": "target", "since_days": since_days, "data": out}

    # global
    res = base.group_by(TransactionLog.status).all()
    return {"group_by": None, "since_days": since_days, "data": {st: c for st, c in res}}

@router.get("/health",
            dependencies=[Depends(oauth2_scheme), Depends(require_scope("admin:read"))])
def admin_health():
    db_ok = False
    version = None
    try:
        with engine.connect() as c:
            version = c.exec_driver_sql("SHOW server_version").scalar_one_or_none()
            db_ok = c.exec_driver_sql("SELECT 1").scalar_one() == 1
    except Exception:
        db_ok = False
    return {
        "db_ok": db_ok,
        "db_version": version,
        "app_env": settings.app_env,
        "app_name": settings.app_name,
    }

@router.get("/logs/export.csv",
            dependencies=[Depends(oauth2_scheme), Depends(require_scope("admin:read"))])
def export_logs_csv(
    db: Session = Depends(get_db),
    source: str | None = Query(None),
    target: str | None = Query(None),
    status: TxStatus | None = Query(None),
    since_days: int | None = Query(None, ge=1, le=365),
):
    q = db.query(TransactionLog)
    if source:
        q = q.filter(TransactionLog.source == source)
    if target:
        q = q.filter(TransactionLog.target == target)
    if status:
        q = q.filter(TransactionLog.status == status)
    if since_days and since_days > 0:
        q = q.filter(TransactionLog.created_at >= (datetime.utcnow() - timedelta(days=since_days)))

    rows = q.order_by(TransactionLog.id.desc()).all()

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id","tx_id","source","target","status","created_at","updated_at","body_sha256","sig_key_id"])
    for r in rows:
        w.writerow([
            r.id, r.tx_id, r.source, r.target, r.status,
            r.created_at.isoformat() if r.created_at else "",
            r.updated_at.isoformat() if r.updated_at else "",
            r.body_sha256 or "",
            r.sig_key_id or "",
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="transaction_logs.csv"'},
    )

def _kpi_window(db: Session, days: int) -> dict:
    since = datetime.utcnow() - timedelta(days=days)
    q = (
        db.query(TransactionLog.status, func.count().label("c"))
          .filter(TransactionLog.created_at >= since)
          .group_by(TransactionLog.status)
          .all()
    )
    counts = {st: c for st, c in q}

    accepted = counts.get(TxStatus.ACCEPTED, 0)
    sent_ok  = counts.get(TxStatus.SENT_OK, 0)
    failed   = counts.get(TxStatus.FAILED, 0)
    retrying = counts.get(TxStatus.RETRYING, 0)

    volume_total = accepted or (sent_ok + failed + retrying)  # accepted = volume reçu
    # Si pour une raison X accepted est 0 (jeu de données partiel), on retombe sur la somme des statuts finaux.
    if volume_total == 0:
        volume_total = sent_ok + failed + retrying

    success_rate = round(sent_ok / volume_total, 4) if volume_total else 0.0
    failure_rate = round(failed  / volume_total, 4) if volume_total else 0.0

    return {
        "volume_total": volume_total,
        "accepted": accepted,
        "sent_ok": sent_ok,
        "failed": failed,
        "retrying": retrying,          # backlog
        "success_rate": success_rate,  # 0.0..1.0
        "failure_rate": failure_rate,  # 0.0..1.0
    }

@router.get("/kpi",
            dependencies=[Depends(oauth2_scheme), Depends(require_scope("admin:read"))])
def kpi(db: Session = Depends(get_db)):
    now = datetime.utcnow().isoformat() + "Z"
    return {
        "generated_at_utc": now,
        "window_24h": _kpi_window(db, 1),
        "window_7d": _kpi_window(db, 7),
    }

STATUSES = [TxStatus.ACCEPTED, TxStatus.SENT_OK, TxStatus.FAILED, TxStatus.RETRYING]

def _floor_now(granularity: Literal["hour","day"]) -> datetime:
    now = datetime.utcnow()
    if granularity == "hour":
        return now.replace(minute=0, second=0, microsecond=0)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)

def _bucket_range(granularity: Literal["hour","day"], periods: int) -> list[datetime]:
    end = _floor_now(granularity)
    step = timedelta(hours=1) if granularity == "hour" else timedelta(days=1)
    start = end - (step * (periods - 1))
    buckets = []
    cur = start
    for _ in range(periods):
        buckets.append(cur)
        cur = cur + step
    return buckets

def _timeseries_window(db: Session, days: int) -> dict:
    # 24h => hour, 7d => day
    granularity: Literal["hour","day"] = "hour" if days == 1 else "day"
    periods = 24 if granularity == "hour" else 7
    buckets = _bucket_range(granularity, periods)

    # Agrégation SQL
    dt_from = buckets[0]
    ts_col = func.date_trunc(granularity, TransactionLog.created_at).label("ts")
    rows = (
        db.query(ts_col, TransactionLog.status, func.count().label("c"))
          .filter(TransactionLog.created_at >= dt_from)
          .group_by(ts_col, TransactionLog.status)
          .order_by(ts_col.asc())
          .all()
    )

    # Pivot -> {ts_iso: {status: count}}
    from collections import defaultdict
    agg = defaultdict(lambda: {st: 0 for st in STATUSES})
    for ts, st, c in rows:
        agg[ts][st] = c

    series = []
    for b in buckets:
        data = {st: 0 for st in STATUSES}
        if b in agg:
            data.update(agg[b])
        item = {
            "ts": (b.isoformat() + "Z") if granularity == "hour" else b.date().isoformat(),
            "ACCEPTED": data[TxStatus.ACCEPTED],
            "SENT_OK":  data[TxStatus.SENT_OK],
            "FAILED":   data[TxStatus.FAILED],
            "RETRYING": data[TxStatus.RETRYING],
        }
        series.append(item)

    return {"granularity": granularity, "series": series}

@router.get("/timeseries",
            dependencies=[Depends(oauth2_scheme), Depends(require_scope("admin:read"))])
def timeseries(db: Session = Depends(get_db)):
    return {
        "generated_at_utc": datetime.utcnow().isoformat() + "Z",
        "window_24h": _timeseries_window(db, 1),
        "window_7d":  _timeseries_window(db, 7),
    }

def _percentile(sorted_vals: list[float], p: float) -> float | None:
    if not sorted_vals:
        return None
    if p <= 0:
        return sorted_vals[0]
    if p >= 1:
        return sorted_vals[-1]
    idx = p * (len(sorted_vals) - 1)
    lo = int(idx)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = idx - lo
    return sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac

def _quality_window(db: Session, days: int) -> dict:
    since = datetime.utcnow() - timedelta(days=days)

    # Totaux simples dans la fenêtre
    q = (
        db.query(TransactionLog.status, func.count().label("c"))
          .filter(TransactionLog.created_at >= since)
          .group_by(TransactionLog.status)
          .all()
    )
    counts = {st: c for st, c in q}
    accepted = counts.get(TxStatus.ACCEPTED, 0)
    sent_ok  = counts.get(TxStatus.SENT_OK, 0)
    failed   = counts.get(TxStatus.FAILED, 0)
    retrying = counts.get(TxStatus.RETRYING, 0)

    # Durées (updated_at - created_at) pour SENT_OK
    ok_rows = (
        db.query(TransactionLog.created_at, TransactionLog.updated_at)
          .filter(TransactionLog.status == TxStatus.SENT_OK)
          .filter(TransactionLog.created_at >= since)
          .all()
    )
    durations = []
    for ca, ua in ok_rows:
        if ca and ua and ua >= ca:
            durations.append((ua - ca).total_seconds())

    durations.sort()
    sample = len(durations)
    median = _percentile(durations, 0.5)
    p90    = _percentile(durations, 0.9)
    avg    = (sum(durations) / sample) if sample else None

    return {
        "accepted": accepted,
        "sent_ok": sent_ok,
        "failed": failed,
        "retrying": retrying,
        "sample_size_success": sample,
        "median_time_to_success_sec": round(median, 3) if median is not None else None,
        "p90_time_to_success_sec":    round(p90, 3)    if p90    is not None else None,
        "avg_time_to_success_sec":    round(avg, 3)    if avg    is not None else None,
    }

@router.get("/quality",
            dependencies=[Depends(oauth2_scheme), Depends(require_scope("admin:read"))])
def quality(db: Session = Depends(get_db)):
    return {
        "generated_at_utc": datetime.utcnow().isoformat() + "Z",
        "window_24h": _quality_window(db, 1),
        "window_7d":  _quality_window(db, 7),
    }
