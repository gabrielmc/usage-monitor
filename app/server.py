"""API e tela (FastAPI). A tela é um HTML único que consulta /api/status."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import db
from .collectors import collect, manual
from .config import Config
from .scheduler import Scheduler

STATIC = Path(__file__).parent / "static"


class ManualInput(BaseModel):
    value: float
    limit: Optional[float] = None
    reset_text: Optional[str] = None


def create_app(cfg: Config, scheduler: Scheduler) -> FastAPI:
    app = FastAPI(title="AI Usage Monitor", docs_url=None, redoc_url=None)

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})

    @app.get("/api/status")
    def status() -> dict:
        quotas = []
        for q in cfg.quotas:
            snap = db.latest_snapshot(q.id)
            quotas.append({
                "id": q.id,
                "name": q.name,
                "collector": q.collector,
                "unit": q.unit,
                "manual_mode": q.manual_mode if q.collector == "manual" else None,
                "running": q.id in scheduler.running,
                "snapshot": snap,
            })
        tok = db.get_kv("tokens")
        return {
            "refresh_seconds": cfg.refresh_seconds,
            "thresholds": {"warn": cfg.warn, "danger": cfg.danger},
            "quotas": quotas,
            "tokens": tok[0] if tok else None,
            "tokens_enabled": cfg.tokens_enabled,
        }

    @app.post("/api/refresh")
    def refresh(quota_id: Optional[str] = None) -> dict:
        scheduler.refresh_now(quota_id)
        return {"ok": True}

    @app.post("/api/manual/{quota_id}")
    def set_manual(quota_id: str, body: ManualInput) -> dict:
        try:
            quota = cfg.quota(quota_id)
        except KeyError:
            raise HTTPException(404, "cota não encontrada")
        if quota.collector != "manual":
            raise HTTPException(400, "esta cota não é manual")
        if quota.manual_mode.startswith("percent") and not 0 <= body.value <= 100:
            raise HTTPException(422, "informe um percentual entre 0 e 100")
        manual.store(quota, body.value, body.limit, body.reset_text)
        db.save_snapshot(quota.id, collect(quota))
        return {"ok": True}

    return app
