"""Dashboard configuration for Antigravity Usage."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_CONFIG_PATH = Path.home() / ".antigravity-usage" / "config.json"


@dataclass
class DashboardConfig:
    context_warn_pct: float = 70.0
    context_critical_pct: float = 85.0
    refresh_seconds: int = 5


# Backwards-compatible alias
QuotaConfig = DashboardConfig


def load_config(path: Path | None = None) -> DashboardConfig:
    cfg_path = path or DEFAULT_CONFIG_PATH
    if not cfg_path.exists():
        return DashboardConfig()
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception:
        return DashboardConfig()
    base = asdict(DashboardConfig())
    for k in base:
        if k in raw and raw[k] is not None:
            try:
                base[k] = type(base[k])(raw[k])
            except (TypeError, ValueError):
                pass
    return DashboardConfig(**base)


def save_config(cfg: DashboardConfig, path: Path | None = None) -> None:
    cfg_path = path or DEFAULT_CONFIG_PATH
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
