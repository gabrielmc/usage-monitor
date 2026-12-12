"""Funções comuns aos coletores."""
from __future__ import annotations

import re
from typing import Any


def parse_number(text: str) -> float:
    """Converte números em formato brasileiro ou americano.

    "1.900" -> 1900 (ponto seguido de 3 dígitos = milhar)
    "18.86" -> 18.86 ; "1.234,5" -> 1234.5 ; "1,234.5" -> 1234.5
    """
    s = text.strip().replace(" ", "").replace(" ", "")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):  # 1.234,56
            s = s.replace(".", "").replace(",", ".")
        else:  # 1,234.56
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", "") if re.fullmatch(r"\d{1,3}(,\d{3})+", s) else s.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")
    return float(s)


def percent_of(used: float | None, limit: float | None) -> float | None:
    if used is None or not limit:
        return None
    return round(used / limit * 100, 1)


def from_text(text: str, pattern: str, reset_pattern: str = "") -> dict[str, Any]:
    """Aplica o pattern do config ao texto visível da página."""
    match = re.search(pattern, text)
    if not match:
        return {"ok": False, "error": "números não encontrados na página (login expirado ou layout mudou?)"}
    groups = match.groupdict()
    used = parse_number(groups["used"]) if groups.get("used") else None
    limit = parse_number(groups["limit"]) if groups.get("limit") else None
    percent = parse_number(groups["percent"]) if groups.get("percent") else percent_of(used, limit)
    reset_text = None
    if reset_pattern:
        r = re.search(reset_pattern, text)
        reset_text = r.group(0).strip() if r else None
    return {"ok": True, "used": used, "limit": limit, "percent": percent, "reset_text": reset_text}
