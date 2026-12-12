"""Cota informada à mão (pela tela ou pela CLI), para ferramentas sem página nem API."""
from __future__ import annotations

from typing import Any

from .. import db
from ..config import QuotaConfig
from .common import percent_of


def collect(quota: QuotaConfig) -> dict[str, Any]:
    row = db.get_manual(quota.id)
    if not row:
        return {"ok": False, "error": "sem valor ainda: clique em ✎ para informar"}
    percent = row["percent"]
    if percent is None:
        percent = percent_of(row["used"], row["limit_value"])
    return {
        "ok": True,
        "used": row["used"],
        "limit": row["limit_value"],
        "percent": percent,
        "reset_text": row["reset_text"],
        "detail": {"manual": True, "informed_at": row["updated_at"]},
    }


def store(quota: QuotaConfig, value: float, limit: float | None = None, reset_text: str | None = None) -> None:
    """Grava conforme manual_mode: percent_left, percent_used ou used_limit."""
    mode = quota.manual_mode
    if mode == "percent_left":
        db.set_manual(quota.id, percent=round(100 - value, 1), reset_text=reset_text)
    elif mode == "percent_used":
        db.set_manual(quota.id, percent=round(value, 1), reset_text=reset_text)
    else:
        db.set_manual(quota.id, used=value, limit=limit, reset_text=reset_text)
