"""Roda os coletores em segundo plano, cada um no seu intervalo.

Duas filas: coletores rápidos (arquivos locais) e coletores de navegador (Playwright),
que rodam um por vez para não abrir vários Chromium ao mesmo tempo.
"""
from __future__ import annotations

import threading
import time

from . import db, tokens
from .collectors import BROWSER_COLLECTORS, collect
from .config import Config

TICK = 2.0


class Scheduler:
    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self._due: dict[str, float] = {}
        self._stop = threading.Event()
        self._wake = threading.Event()
        self.running: set[str] = set()

    def start(self) -> None:
        threading.Thread(target=self._loop, args=(False,), name="coletores", daemon=True).start()
        threading.Thread(target=self._loop, args=(True,), name="navegador", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def refresh_now(self, quota_id: str | None = None) -> None:
        for q in self.cfg.quotas:
            if quota_id in (None, q.id):
                self._due[q.id] = 0
        if quota_id in (None, "__tokens__"):
            self._due["__tokens__"] = 0
        self._wake.set()

    def _jobs(self, browser: bool):
        for q in self.cfg.quotas:
            if (q.collector in BROWSER_COLLECTORS) == browser:
                yield q.id, q.interval_minutes * 60, (lambda q=q: db.save_snapshot(q.id, collect(q)))
        if not browser and self.cfg.tokens_enabled:
            yield "__tokens__", self.cfg.tokens_interval_minutes * 60, self._collect_tokens

    def _collect_tokens(self) -> None:
        db.set_kv("tokens", tokens.collect(self.cfg.tokens_db_path))

    def _loop(self, browser: bool) -> None:
        while not self._stop.is_set():
            now = time.time()
            for job_id, interval, run in self._jobs(browser):
                if self._due.get(job_id, 0) <= now:
                    self.running.add(job_id)
                    try:
                        run()
                    finally:
                        self.running.discard(job_id)
                        self._due[job_id] = time.time() + max(interval, 30)
            self._wake.wait(TICK)
            self._wake.clear()
