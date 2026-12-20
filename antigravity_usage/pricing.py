"""API list pricing and context window limits for models used in Antigravity.

All rates are USD per 1,000,000 tokens: input, cache_read, cache_write, output.
Default cache write rates follow real provider billing:
- Claude models: 1.25x input (Anthropic 5-minute TTL cache creation)
- Gemini models: 1.0x input (implicit prompt caching has no write surcharge)
Context limits are in tokens.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

CACHE_WRITE_MULT_BY_FAMILY: dict[str, float] = {
    "claude": 1.25,
    "gemini": 1.0,
}


def cache_write_multiplier(family: str) -> float:
    """Return realistic default cache-write multiplier relative to input price."""
    return CACHE_WRITE_MULT_BY_FAMILY.get(family, 1.0)


@dataclass(frozen=True)
class ModelSpec:
    canonical: str
    label: str
    family: str  # "gemini" | "claude" | "other"
    input_per_m: float
    cache_read_per_m: float
    output_per_m: float
    context_limit: int
    cache_write_per_m: float | None = None

    def __post_init__(self) -> None:
        if self.cache_write_per_m is None:
            object.__setattr__(
                self,
                "cache_write_per_m",
                round(self.input_per_m * cache_write_multiplier(self.family), 6),
            )


# Public/reference API list rates (USD per 1M tokens) and context window sizes.
# Effort suffixes (-minimal, -low, -medium, -high, -xhigh) and trailing date stamps
# are normalized before lookup.
MODEL_SPECS: dict[str, ModelSpec] = {
    # Gemini Helium & 4 family (Antigravity 2026-12, aligned with antigravity-wrapped)
    "gemini-helium": ModelSpec("gemini-helium", "Gemini Helium", "gemini", 1.50, 0.075, 7.50, 1_000_000),
    "gemini-4-helium": ModelSpec("gemini-4-helium", "Gemini Helium", "gemini", 1.50, 0.075, 7.50, 1_000_000),
    "gemini-4-neon": ModelSpec("gemini-4-neon", "Gemini 4 Neon", "gemini", 2.50, 0.25, 15.00, 1_000_000),
    "gemini-4-hydrogen": ModelSpec("gemini-4-hydrogen", "Gemini 4 Hydrogen", "gemini", 1.25, 0.125, 10.00, 1_000_000),
    "gemini-4-hydrogen-tiered": ModelSpec(
        "gemini-4-hydrogen-tiered", "Gemini 4 Hydrogen Tiered", "gemini", 1.25, 0.125, 10.00, 1_000_000
    ),
    "gemini-4-carbon": ModelSpec("gemini-4-carbon", "Gemini 4 Carbon", "gemini", 0.50, 0.05, 3.00, 1_000_000),
    "gemini-4-argon": ModelSpec("gemini-4-argon", "Gemini 4 Argon", "gemini", 0.30, 0.03, 2.50, 1_000_000),
    "gemini-4-pro": ModelSpec("gemini-4-pro", "Gemini 4 Pro", "gemini", 2.50, 0.25, 15.00, 1_000_000),
    "gemini-4-flash": ModelSpec("gemini-4-flash", "Gemini 4 Flash", "gemini", 0.30, 0.03, 2.50, 1_000_000),
    "gemini-pro-orchestrator-neon": ModelSpec(
        "gemini-pro-orchestrator-neon", "Gemini Pro Orchestrator", "gemini", 2.50, 0.25, 15.00, 1_000_000
    ),
    "gemini-flash-worker-agy": ModelSpec(
        "gemini-flash-worker-agy", "Gemini Flash Worker", "gemini", 0.30, 0.03, 2.50, 1_000_000
    ),
    # Gemini 3.x & 2.5 family
    "gemini-3.8-flash": ModelSpec("gemini-3.8-flash", "Gemini 3.8 Flash", "gemini", 0.30, 0.03, 2.50, 1_000_000),
    "gemini-3.5-pro": ModelSpec("gemini-3.5-pro", "Gemini 3.5 Pro", "gemini", 1.25, 0.125, 10.00, 1_000_000),
    "gemini-3-pro": ModelSpec("gemini-3-pro", "Gemini 3 Pro", "gemini", 2.00, 0.20, 12.00, 1_000_000),
    "gemini-3-flash": ModelSpec("gemini-3-flash", "Gemini 3 Flash", "gemini", 0.50, 0.05, 3.00, 1_000_000),
    "gemini-2.5-pro": ModelSpec("gemini-2.5-pro", "Gemini 2.5 Pro", "gemini", 1.25, 0.125, 10.00, 1_000_000),
    "gemini-2.5-flash": ModelSpec("gemini-2.5-flash", "Gemini 2.5 Flash", "gemini", 0.30, 0.03, 2.50, 1_000_000),
    # Claude family available inside Antigravity (aligned with claude-wrapped 2026-12)
    "claude-opus-5-5": ModelSpec("claude-opus-5-5", "Claude Opus 5.5", "claude", 4.00, 0.20, 20.00, 1_000_000),
    "claude-opus-5": ModelSpec("claude-opus-5", "Claude Opus 5", "claude", 5.00, 0.50, 25.00, 1_000_000),
    "claude-opus-4-8": ModelSpec("claude-opus-4-8", "Claude Opus 4.8", "claude", 5.00, 0.50, 25.00, 1_000_000),
    "claude-opus-4-7": ModelSpec("claude-opus-4-7", "Claude Opus 4.7", "claude", 5.00, 0.50, 25.00, 1_000_000),
    "claude-opus-4-6": ModelSpec("claude-opus-4-6", "Claude Opus 4.6", "claude", 5.00, 0.50, 25.00, 1_000_000),
    "claude-opus-4-5": ModelSpec("claude-opus-4-5", "Claude Opus 4.5", "claude", 5.00, 0.50, 25.00, 200_000),
    "claude-opus-4-1": ModelSpec("claude-opus-4-1", "Claude Opus 4.1", "claude", 15.00, 1.50, 75.00, 200_000),
    "claude-fable-5-2": ModelSpec("claude-fable-5-2", "Claude Fable 5.2", "claude", 8.00, 0.20, 40.00, 1_000_000),
    "claude-fable-5-1": ModelSpec("claude-fable-5-1", "Claude Fable 5.1", "claude", 10.00, 0.25, 50.00, 1_000_000),
    "claude-fable-5": ModelSpec("claude-fable-5", "Claude Fable 5", "claude", 10.00, 1.00, 50.00, 1_000_000),
    "claude-sonnet-5-5": ModelSpec("claude-sonnet-5-5", "Claude Sonnet 5.5", "claude", 2.00, 0.10, 10.00, 1_000_000),
    "claude-sonnet-5": ModelSpec("claude-sonnet-5", "Claude Sonnet 5", "claude", 2.00, 0.20, 10.00, 1_000_000),
    "claude-sonnet-4-6": ModelSpec("claude-sonnet-4-6", "Claude Sonnet 4.6", "claude", 3.00, 0.30, 15.00, 1_000_000),
    "claude-sonnet-4-5": ModelSpec("claude-sonnet-4-5", "Claude Sonnet 4.5", "claude", 3.00, 0.30, 15.00, 200_000),
    "claude-sonnet-4": ModelSpec("claude-sonnet-4", "Claude Sonnet 4", "claude", 3.00, 0.30, 15.00, 200_000),
    "claude-haiku-5-5": ModelSpec("claude-haiku-5-5", "Claude Haiku 5.5", "claude", 0.10, 0.01, 0.50, 1_000_000),
    "claude-haiku-4-5": ModelSpec("claude-haiku-4-5", "Claude Haiku 4.5", "claude", 1.00, 0.10, 5.00, 200_000),
}
# Whole-request rates when prompt tokens (input + cache_read) exceed threshold:
# canonical -> (threshold, (input_per_m, cache_read_per_m, output_per_m)).
LONG_CONTEXT_RATES: dict[str, tuple[int, tuple[float, float, float]]] = {
    "claude-haiku-5-5": (100_000, (0.50, 0.05, 2.50)),
}

_EFFORT_RE = re.compile(r"-(?:minimal|low|medium|high|xhigh|max)$", re.IGNORECASE)
_DATE_RE = re.compile(r"-\d{8}$")
_PREVIEW_RE = re.compile(r"-(?:preview|exp)(?:-\d{2}-\d{2})?$", re.IGNORECASE)


def normalize_model(raw: str | None) -> str:
    """Strip Antigravity effort/date suffixes without blind family fallback."""
    if not raw:
        return "unknown"
    s = raw.strip().lower()
    if s in MODEL_SPECS:
        return s
    s = _EFFORT_RE.sub("", s)
    if s in MODEL_SPECS:
        return s
    s = _DATE_RE.sub("", s)
    if s in MODEL_SPECS:
        return s
    s = _PREVIEW_RE.sub("", s)
    return s


def load_custom_prices(path: str | Path | None) -> dict[str, ModelSpec]:
    """Load optional JSON price overrides.

    Format:
      {
        "gemini-4-neon": {"input": 1.25, "cache_read": 0.125, "cache_write": 1.25, "output": 10.0, "context_limit": 1000000}
      }
    """
    specs = dict(MODEL_SPECS)
    if not path:
        return specs
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    for raw_name, cfg in data.items():
        key = normalize_model(raw_name)
        existing = specs.get(key)
        inp = float(cfg.get("input", existing.input_per_m if existing else 0.0))
        cache = float(cfg.get("cache_read", existing.cache_read_per_m if existing else inp * 0.1))
        out = float(cfg.get("output", existing.output_per_m if existing else 0.0))
        ctx = int(cfg.get("context_limit", existing.context_limit if existing else 1_000_000))
        family = cfg.get(
            "family",
            existing.family if existing else ("claude" if "claude" in key else "gemini" if "gemini" in key else "other"),
        )
        if "cache_write" in cfg:
            cache_write = float(cfg["cache_write"])
        elif existing is not None and "input" not in cfg and "family" not in cfg:
            cache_write = existing.cache_write_per_m
        else:
            cache_write = round(inp * cache_write_multiplier(family), 6)
        label = cfg.get("label", existing.label if existing else prettify_model_name(key))
        specs[key] = ModelSpec(key, label, family, inp, cache, out, ctx, cache_write)
    return specs


def prettify_model_name(canonical: str) -> str:
    if canonical in MODEL_SPECS:
        return MODEL_SPECS[canonical].label
    if not canonical or canonical == "unknown":
        return "Unknown Model"
    parts = canonical.replace("_", "-").split("-")
    return " ".join(p.upper() if p == "agy" else p.capitalize() for p in parts)


def get_model_spec(raw_model: str | None, specs: dict[str, ModelSpec] | None = None) -> ModelSpec | None:
    catalog = specs if specs is not None else MODEL_SPECS
    key = normalize_model(raw_model)
    return catalog.get(key)


def context_limit_for_model(raw_model: str | None, specs: dict[str, ModelSpec] | None = None) -> int:
    spec = get_model_spec(raw_model, specs)
    if spec is not None:
        return spec.context_limit
    key = normalize_model(raw_model)
    if "claude" in key:
        return 200_000
    return 1_000_000


@dataclass(frozen=True)
class CostBreakdown:
    input_cost: float
    cache_read_cost: float
    output_cost: float
    total_cost: float
    uncached_equivalent_cost: float
    cache_savings: float
    priced: bool
    cache_write_cost: float = 0.0


def calculate_cost(
    raw_model: str | None,
    input_tokens: int,
    cache_read_tokens: int,
    output_tokens: int,
    specs: dict[str, ModelSpec] | None = None,
    cache_write_tokens: int = 0,
) -> CostBreakdown:
    spec = get_model_spec(raw_model, specs)
    if spec is None:
        return CostBreakdown(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, False, 0.0)

    input_per_m = spec.input_per_m
    cache_read_per_m = spec.cache_read_per_m
    output_per_m = spec.output_per_m
    cw_rate = spec.cache_write_per_m if spec.cache_write_per_m is not None else spec.input_per_m

    # Apply long-context tier when using built-in rates (never clobber user overrides)
    if spec.canonical in LONG_CONTEXT_RATES and spec == MODEL_SPECS.get(spec.canonical):
        limit, (lc_in, lc_cache, lc_out) = LONG_CONTEXT_RATES[spec.canonical]
        if (input_tokens + cache_read_tokens + cache_write_tokens) > limit:
            input_per_m, cache_read_per_m, output_per_m = lc_in, lc_cache, lc_out
            cw_rate = round(lc_in * cache_write_multiplier(spec.family), 6)

    inp_c = (input_tokens / 1_000_000.0) * input_per_m
    cache_c = (cache_read_tokens / 1_000_000.0) * cache_read_per_m
    cw_c = (cache_write_tokens / 1_000_000.0) * cw_rate
    out_c = (output_tokens / 1_000_000.0) * output_per_m
    total_c = inp_c + cache_c + cw_c + out_c

    # What this step would have cost without prompt caching (all prompt tokens billed at full input rate)
    uncached_equiv = ((input_tokens + cache_read_tokens + cache_write_tokens) / 1_000_000.0) * input_per_m + out_c
    savings = max(0.0, uncached_equiv - total_c)
    return CostBreakdown(inp_c, cache_c, out_c, total_c, uncached_equiv, savings, True, cw_c)
