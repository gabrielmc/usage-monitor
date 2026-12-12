"""Limites do Codex lidos dos arquivos de sessão locais (~/.codex/sessions/**/rollout-*.jsonl).

Cada evento "token_count" traz rate_limits.primary (janela curta, ex.: 5 h) e
rate_limits.secondary (janela semanal), com used_percent e resets_at.
Formato não oficial: se o Codex mudar, este coletor mostra erro em vez de inventar número.
"""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from ..config import QuotaConfig, expand

TAIL_BYTES = 512 * 1024


def _windows_label(minutes: float | None) -> str:
    if not minutes:
        return "janela"
    if minutes >= 1440:
        days = round(minutes / 1440)
        return "1 dia" if days == 1 else f"{days} dias"
    return f"{round(minutes / 60)} h"


def _reset_text(window: dict[str, Any]) -> str | None:
    ts = window.get("resets_at")
    if ts is None and window.get("resets_in_seconds") is not None:
        ts = time.time() + float(window["resets_in_seconds"])
    if ts is None:
        return None
    return "Renova em " + datetime.fromtimestamp(float(ts)).strftime("%d/%m %H:%M")


def latest_rate_limits(sessions_dir: Path, max_files: int = 20) -> tuple[dict[str, Any], Path] | None:
    files = sorted(sessions_dir.rglob("rollout-*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    for path in files[:max_files]:
        with path.open("rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(max(0, size - TAIL_BYTES))
            lines = fh.read().decode("utf-8", errors="ignore").splitlines()
        for line in reversed(lines):
            if "rate_limits" not in line:
                continue
            try:
                payload = json.loads(line).get("payload") or {}
            except json.JSONDecodeError:
                continue
            limits = payload.get("rate_limits")
            if isinstance(limits, dict) and isinstance(limits.get("primary"), dict):
                return limits, path
    return None


def collect(quota: QuotaConfig) -> dict[str, Any]:
    sessions_dir = expand(quota.sessions_dir)
    if not sessions_dir.exists():
        return {"ok": False, "error": f"pasta não encontrada: {sessions_dir} (Codex instalado?)"}
    found = latest_rate_limits(sessions_dir)
    if not found:
        return {"ok": False, "error": "nenhum limite registrado ainda; use o Codex uma vez"}
    limits, path = found
    primary = limits.get("primary") or {}
    secondary = limits.get("secondary") or {}
    windows = []
    for w in (primary, secondary):
        if w.get("used_percent") is not None:
            windows.append({
                "label": _windows_label(w.get("window_minutes")),
                "percent": round(float(w["used_percent"]), 1),
                "reset_text": _reset_text(w),
            })
    # A barra principal mostra a janela mais apertada.
    main = max(windows, key=lambda w: w["percent"]) if windows else {}
    return {
        "ok": bool(windows),
        "percent": main.get("percent"),
        "reset_text": main.get("reset_text"),
        "detail": {
            "windows": windows,
            "plan": limits.get("plan_type"),
            "sampled_at": path.stat().st_mtime,
        },
        "error": None if windows else "evento sem used_percent",
    }
