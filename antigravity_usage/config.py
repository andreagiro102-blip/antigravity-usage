"""Quota & budget configuration and plan presets for Antigravity Usage."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_CONFIG_PATH = Path.home() / ".antigravity-usage" / "config.json"


@dataclass
class QuotaConfig:
    plan: str = "pro"
    five_hour_token_limit: int = 25_000_000
    five_hour_cost_limit: float = 15.0
    daily_cost_limit: float = 25.0
    monthly_cost_limit: float = 200.0
    context_warn_pct: float = 70.0
    context_critical_pct: float = 85.0
    refresh_seconds: int = 5


PLAN_PRESETS: dict[str, dict] = {
    "free": {
        "label": "Antigravity Free",
        "five_hour_token_limit": 8_000_000,
        "five_hour_cost_limit": 5.0,
        "daily_cost_limit": 10.0,
        "monthly_cost_limit": 50.0,
    },
    "pro": {
        "label": "Antigravity Pro",
        "five_hour_token_limit": 25_000_000,
        "five_hour_cost_limit": 15.0,
        "daily_cost_limit": 25.0,
        "monthly_cost_limit": 200.0,
    },
    "ultra": {
        "label": "Antigravity Ultra",
        "five_hour_token_limit": 100_000_000,
        "five_hour_cost_limit": 60.0,
        "daily_cost_limit": 100.0,
        "monthly_cost_limit": 800.0,
    },
    "custom": {
        "label": "Custom Budget",
        "five_hour_token_limit": 25_000_000,
        "five_hour_cost_limit": 15.0,
        "daily_cost_limit": 25.0,
        "monthly_cost_limit": 200.0,
    },
}


def load_config(path: Path | None = None) -> QuotaConfig:
    cfg_path = path or DEFAULT_CONFIG_PATH
    if not cfg_path.exists():
        return QuotaConfig()
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception:
        return QuotaConfig()
    base = asdict(QuotaConfig())
    for k in base:
        if k in raw and raw[k] is not None:
            try:
                base[k] = type(base[k])(raw[k])
            except (TypeError, ValueError):
                pass
    return QuotaConfig(**base)


def save_config(cfg: QuotaConfig, path: Path | None = None) -> None:
    cfg_path = path or DEFAULT_CONFIG_PATH
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")


def apply_plan_preset(cfg: QuotaConfig, plan: str) -> QuotaConfig:
    key = plan.lower().strip()
    if key in PLAN_PRESETS and key != "custom":
        preset = PLAN_PRESETS[key]
        return QuotaConfig(
            plan=key,
            five_hour_token_limit=int(preset["five_hour_token_limit"]),
            five_hour_cost_limit=float(preset["five_hour_cost_limit"]),
            daily_cost_limit=float(preset["daily_cost_limit"]),
            monthly_cost_limit=float(preset["monthly_cost_limit"]),
            context_warn_pct=cfg.context_warn_pct,
            context_critical_pct=cfg.context_critical_pct,
            refresh_seconds=cfg.refresh_seconds,
        )
    cfg.plan = key if key in PLAN_PRESETS else "custom"
    return cfg
