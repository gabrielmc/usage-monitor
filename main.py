#!/usr/bin/env python3
"""AI Usage Monitor — mini tela com o consumo das ferramentas de IA.

Uso:
  python main.py                 # sobe o monitor e abre a mini janela
  python main.py login <id>      # entra na conta (Copilot, JetBrains...) uma vez
  python main.py probe <id>      # mostra o texto da página, para ajustar o pattern
  python main.py check           # roda todos os coletores uma vez e mostra o resultado
  python main.py set <id> <valor> [--limit N] [--reset "texto"]   # cota manual
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import threading
import time
import webbrowser

from app import config, db, tokens
from app.collectors import collect, manual, playwright_page

APP_BROWSERS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser")


def open_window(url: str, size: str) -> None:
    """Abre como janela de app (sem abas), se houver Chrome/Chromium; senão, navegador padrão."""
    for name in APP_BROWSERS:
        exe = shutil.which(name)
        if exe:
            profile = config.DATA_DIR / "window-profile"
            subprocess.Popen(
                [exe, f"--app={url}", f"--window-size={size}", f"--user-data-dir={profile}",
                 "--no-first-run", "--no-default-browser-check"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
            )
            return
    webbrowser.open(url)


def cmd_run(cfg: config.Config, no_window: bool) -> None:
    import uvicorn

    from app.scheduler import Scheduler
    from app.server import create_app

    config.ensure_dirs()
    scheduler = Scheduler(cfg)
    scheduler.start()
    url = f"http://{cfg.host}:{cfg.port}/"
    if cfg.open_window and not no_window:
        threading.Timer(1.5, open_window, args=(url, cfg.window_size)).start()
    print(f"AI Usage Monitor em {url}  (Ctrl+C para sair)")
    uvicorn.run(create_app(cfg, scheduler), host=cfg.host, port=cfg.port, log_level="warning")


def cmd_check(cfg: config.Config) -> None:
    for q in cfg.quotas:
        t0 = time.time()
        result = collect(q)
        db.save_snapshot(q.id, result)
        status = "ok " if result.get("ok") else "ERRO"
        pct = result.get("percent")
        line = f"[{status}] {q.name:<32} " + (f"{pct:>5}%" if pct is not None else "    – ")
        if result.get("used") is not None:
            line += f"  {result['used']} / {result.get('limit')} {q.unit}"
        if result.get("reset_text"):
            line += f"  · {result['reset_text']}"
        if result.get("error"):
            line += f"  · {result['error']}"
        print(line + f"  ({time.time() - t0:.1f}s)")
    if cfg.tokens_enabled:
        t = tokens.collect(cfg.tokens_db_path)
        db.set_kv("tokens", t)
        if not t["ok"]:
            print(f"[ERRO] Tokens: {t['error']}")
            return
        print("\nTokens hoje (entrada nova + saída):")
        for a in t["periods"]["today"] or [{"agent": "nenhum consumo hoje", "total": 0, "calls": 0}]:
            print(f"  {a['agent']:<14} {a['total']:>12,} tokens  {a['calls']:>5} respostas".replace(",", "."))


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Usage Monitor")
    sub = parser.add_subparsers(dest="cmd")
    run = sub.add_parser("run", help="sobe o monitor (padrão)")
    run.add_argument("--no-window", action="store_true", help="não abre a mini janela")
    sub.add_parser("check", help="roda todos os coletores uma vez")
    for name, helptext in (("login", "entra na conta da cota (navegador visível)"),
                           ("probe", "mostra o texto da página da cota")):
        p = sub.add_parser(name, help=helptext)
        p.add_argument("quota_id")
    s = sub.add_parser("set", help="informa o valor de uma cota manual")
    s.add_argument("quota_id")
    s.add_argument("value", type=float, help="valor conforme manual_mode (ex.: %% restante)")
    s.add_argument("--limit", type=float)
    s.add_argument("--reset", help='texto de renovação, ex.: "em 3d 18h"')
    args = parser.parse_args()

    cfg = config.load()
    if args.cmd in (None, "run"):
        cmd_run(cfg, getattr(args, "no_window", False))
    elif args.cmd == "check":
        cmd_check(cfg)
    elif args.cmd == "login":
        playwright_page.login(cfg.quota(args.quota_id))
        print("Sessão salva. Teste com: python main.py check")
    elif args.cmd == "probe":
        quota = cfg.quota(args.quota_id)
        final_url, text = playwright_page.page_text(quota)
        print(f"URL final: {final_url}\n" + "-" * 60)
        print(text[:4000])
    elif args.cmd == "set":
        quota = cfg.quota(args.quota_id)
        if quota.collector != "manual":
            sys.exit(f"'{quota.id}' não é uma cota manual")
        manual.store(quota, args.value, args.limit, args.reset)
        db.save_snapshot(quota.id, collect(quota))
        print(f"{quota.name}: valor salvo.")


if __name__ == "__main__":
    main()
