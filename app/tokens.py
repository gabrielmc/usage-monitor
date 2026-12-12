"""Consumo de tokens por agente e por modelo, lido do banco do ai-memory (somente leitura).

O ai-memory grava cada resposta do modelo na tabela token_calls (Claude Code, OpenCode 2,
Codex...). Aqui só agregamos por período. Nada é escrito no banco do ai-memory.
"""
from __future__ import annotations

import sqlite3
import time
from datetime import datetime, timedelta
from typing import Any

from .config import expand

AGENT_NAMES = {
    "claude-code": "Claude Code",
    "opencode": "OpenCode",
    "opencode2": "OpenCode",
    "open-code": "OpenCode",
    "codex": "Codex",
    "antigravity-cli": "Antigravity",
    "copilot-cli": "Copilot CLI",
    "gemini-cli": "Gemini CLI",
    "cursor": "Cursor",
}


def _scale(conn: sqlite3.Connection) -> float:
    """Descobre a unidade de observed_at (µs, ms ou s) pelo tamanho do número."""
    row = conn.execute("SELECT MAX(observed_at) FROM token_calls").fetchone()
    biggest = row[0] or 0
    if biggest > 1e15:
        return 1_000_000
    if biggest > 1e12:
        return 1_000
    return 1


def period_starts(now: datetime | None = None) -> dict[str, float]:
    now = now or datetime.now()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return {
        "today": today.timestamp(),
        "week": (today - timedelta(days=6)).timestamp(),
        "month": today.replace(day=1).timestamp(),
    }


def collect(db_path: str) -> dict[str, Any]:
    path = expand(db_path)
    if not path.exists():
        return {"ok": False, "error": f"banco do ai-memory não encontrado: {path}"}
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
    try:
        scale = _scale(conn)
        periods: dict[str, Any] = {}
        for name, start in period_starts().items():
            rows = conn.execute(
                """
                SELECT s.agent_kind, COALESCE(NULLIF(c.model, ''), '?') AS model,
                       SUM(c.input_tokens), SUM(c.output_tokens),
                       SUM(c.cache_read_tokens), SUM(c.cache_write_tokens), COUNT(*)
                FROM token_calls c JOIN sessions s ON s.id = c.session_id
                WHERE c.observed_at >= ?
                GROUP BY s.agent_kind, model
                """,
                (start * scale,),
            ).fetchall()
            agents: dict[str, dict[str, Any]] = {}
            for kind, model, inp, out, cread, cwrite, calls in rows:
                label = AGENT_NAMES.get(kind, kind)
                a = agents.setdefault(label, {
                    "agent": label, "input": 0, "output": 0, "cache_read": 0,
                    "cache_write": 0, "calls": 0, "models": {},
                })
                a["input"] += inp or 0
                a["output"] += out or 0
                a["cache_read"] += cread or 0
                a["cache_write"] += cwrite or 0
                a["calls"] += calls or 0
                a["models"][model] = a["models"].get(model, 0) + (inp or 0) + (out or 0)
            for a in agents.values():
                a["total"] = a["input"] + a["output"]  # entrada nova + saída (cache à parte)
                a["models"] = sorted(
                    ({"model": m, "tokens": t} for m, t in a["models"].items()),
                    key=lambda x: x["tokens"], reverse=True,
                )
            periods[name] = sorted(agents.values(), key=lambda a: a["total"], reverse=True)
        return {"ok": True, "periods": periods, "collected_at": time.time()}
    except sqlite3.Error as exc:
        return {"ok": False, "error": f"erro lendo o ai-memory: {exc}"}
    finally:
        conn.close()
