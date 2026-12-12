"""Leitura do config.toml e caminhos da aplicação."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:  # Ubuntu 22.04 vem com Python 3.10
    import tomli as tomllib

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("AI_USAGE_MONITOR_HOME", "~/.local/share/ai-usage-monitor")).expanduser()
PROFILES_DIR = DATA_DIR / "profiles"
DB_PATH = DATA_DIR / "monitor.sqlite"


def expand(path: str) -> Path:
    return Path(os.path.expandvars(path)).expanduser()


@dataclass
class QuotaConfig:
    id: str
    name: str
    collector: str
    unit: str = ""
    url: str = ""
    pattern: str = ""
    reset_pattern: str = ""
    interval_minutes: float = 15
    manual_mode: str = "used_limit"  # used_limit | percent_used | percent_left
    sessions_dir: str = "~/.codex/sessions"
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class Config:
    host: str = "127.0.0.1"
    port: int = 8585
    refresh_seconds: int = 30
    open_window: bool = True
    window_size: str = "480,860"
    warn: float = 70
    danger: float = 90
    quotas: list[QuotaConfig] = field(default_factory=list)
    tokens_enabled: bool = True
    tokens_db_path: str = "~/.local/share/ai-memory/db/memory.sqlite"
    tokens_interval_minutes: float = 1

    def quota(self, quota_id: str) -> QuotaConfig:
        for q in self.quotas:
            if q.id == quota_id:
                return q
        raise KeyError(f"cota '{quota_id}' não existe no config.toml")


def load(path: Path | None = None) -> Config:
    path = path or Path(os.environ.get("AI_USAGE_MONITOR_CONFIG", ROOT / "config.toml"))
    if not path.exists():
        raise SystemExit(
            f"config não encontrado: {path}\n"
            "Crie a partir do exemplo: cp config.example.toml config.toml"
        )
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    server = raw.get("server", {})
    thresholds = raw.get("thresholds", {})
    tokens = raw.get("tokens", {})
    known = set(QuotaConfig.__dataclass_fields__) - {"extra"}
    quotas = []
    for item in raw.get("quota", []):
        base = {k: v for k, v in item.items() if k in known}
        extra = {k: v for k, v in item.items() if k not in known}
        quotas.append(QuotaConfig(**base, extra=extra))
    ids = [q.id for q in quotas]
    if len(ids) != len(set(ids)):
        raise SystemExit("config.toml: há dois [[quota]] com o mesmo id")
    return Config(
        host=server.get("host", "127.0.0.1"),
        port=int(server.get("port", 8585)),
        refresh_seconds=int(server.get("refresh_seconds", 30)),
        open_window=bool(server.get("open_window", True)),
        window_size=str(server.get("window_size", "480,860")),
        warn=float(thresholds.get("warn", 70)),
        danger=float(thresholds.get("danger", 90)),
        quotas=quotas,
        tokens_enabled=bool(tokens.get("enabled", True)),
        tokens_db_path=tokens.get("db_path", "~/.local/share/ai-memory/db/memory.sqlite"),
        tokens_interval_minutes=float(tokens.get("interval_minutes", 1)),
    )


def ensure_dirs() -> None:
    for d in (DATA_DIR, PROFILES_DIR):
        d.mkdir(parents=True, exist_ok=True)
        os.chmod(d, 0o700)  # perfis guardam cookies de login
