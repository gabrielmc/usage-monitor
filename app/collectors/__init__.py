"""Coletores: cada um devolve um dict com ok, used, limit, percent, reset_text, detail, error."""
from __future__ import annotations

from typing import Any, Callable

from ..config import QuotaConfig
from . import codex_local, manual, playwright_page

COLLECTORS: dict[str, Callable[[QuotaConfig], dict[str, Any]]] = {
    "playwright": playwright_page.collect,
    "codex_local": codex_local.collect,
    "manual": manual.collect,
}

# Coletores que abrem navegador rodam em fila, um por vez.
BROWSER_COLLECTORS = {"playwright"}


def collect(quota: QuotaConfig) -> dict[str, Any]:
    fn = COLLECTORS.get(quota.collector)
    if fn is None:
        return {"ok": False, "error": f"coletor desconhecido: {quota.collector}"}
    try:
        return fn(quota)
    except Exception as exc:  # um coletor quebrado não derruba os outros
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
