"""Lê uma página logada com Playwright e extrai os números com regex.

Cada cota usa um perfil de navegador próprio em ~/.local/share/ai-usage-monitor/profiles/<id>.
O login é feito uma vez, com janela visível: python main.py login <id>
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ..config import PROFILES_DIR, QuotaConfig, ensure_dirs
from .common import from_text

LOGIN_HINTS = ("login", "signin", "sign-in", "sign_in", "auth", "sso", "oauth")


def profile_dir(quota: QuotaConfig) -> Path:
    ensure_dirs()
    path = PROFILES_DIR / quota.id
    path.mkdir(parents=True, exist_ok=True)
    return path


def page_text(quota: QuotaConfig, headless: bool = True, wait_ms: int = 4000) -> tuple[str, str]:
    """Abre a URL com o perfil salvo e devolve (url_final, texto_visível)."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(profile_dir(quota)), headless=headless, viewport={"width": 1280, "height": 900}
        )
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(quota.url, wait_until="domcontentloaded", timeout=45000)
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except Exception:
                pass  # SPAs às vezes nunca ficam "idle"; o texto já costuma estar lá
            page.wait_for_timeout(wait_ms)
            return page.url, page.inner_text("body")
        finally:
            ctx.close()


def collect(quota: QuotaConfig) -> dict[str, Any]:
    if not quota.url or "SEU-ORG-ID" in quota.url:
        return {"ok": False, "error": "configure a url desta cota no config.toml"}
    final_url, text = page_text(quota)
    result = from_text(text, quota.pattern, quota.reset_pattern)
    if not result["ok"] and any(h in final_url.lower() for h in LOGIN_HINTS):
        result["error"] = f"login necessário: python main.py login {quota.id}"
    result["detail"] = {"source": final_url}
    return result


def login(quota: QuotaConfig) -> None:
    """Abre o navegador visível para você entrar na conta; o perfil guarda a sessão."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(profile_dir(quota)), headless=False, viewport={"width": 1280, "height": 900}
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(quota.url or "about:blank")
        print(f"\nEntre na sua conta na janela aberta ({quota.name}).")
        print("Quando a página com o consumo aparecer, volte aqui e tecle Enter.")
        input()
        ctx.close()
