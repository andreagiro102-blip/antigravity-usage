"""Metrics aggregation for context windows, rolling usage windows, API costs, and token breakdowns."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timedelta, timezone

from .config import DashboardConfig
from .pricing import (
    MODEL_SPECS,
    ModelSpec,
    calculate_cost,
    context_limit_for_model,
    prettify_model_name,
)
from .scan import ConversationRecord, ScanResult, TokenStep

VALID_RANGES = ("5h", "24h", "7d", "30d", "all")


def _range_cutoff(range_key: str, now: datetime) -> datetime | None:
    if range_key == "5h":
        return now - timedelta(hours=5)
    if range_key == "24h":
        return now - timedelta(hours=24)
    if range_key == "7d":
        return now - timedelta(days=7)
    if range_key == "30d":
        return now - timedelta(days=30)
    return None


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _window_buckets(steps: list[TokenStep], start: datetime, bucket: timedelta, count: int) -> list[dict]:
    """Split a rolling window into equal time buckets, oldest first."""
    buckets = [
        {
            "start": _iso(start + bucket * i),
            "input_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
        }
        for i in range(count)
    ]
    for st in steps:
        if st.timestamp < start:
            continue
        # A step stamped exactly "now", or slightly ahead of this clock, belongs to the last bucket.
        b = buckets[min(count - 1, (st.timestamp - start) // bucket)]
        b["input_tokens"] += st.input_tokens
        b["cache_read_tokens"] += st.cache_read_tokens
        b["cache_write_tokens"] += st.cache_write_tokens
        b["output_tokens"] += st.output_tokens
        b["total_tokens"] += st.input_tokens + st.cache_read_tokens + st.cache_write_tokens + st.output_tokens
    return buckets


def compute_dashboard_data(
    scan: ScanResult,
    config: DashboardConfig,
    range_key: str = "7d",
    specs: dict[str, ModelSpec] | None = None,
    hide_projects: bool = False,
    now: datetime | None = None,
) -> dict:
    """Compute the full JSON-serializable payload consumed by the dashboard and CLI."""
    catalog = specs if specs is not None else MODEL_SPECS
    rk = range_key if range_key in VALID_RANGES else "7d"
    ref_now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    local_tz = datetime.now().astimezone().tzinfo or timezone.utc
    local_now = ref_now.astimezone(local_tz)
    cutoff = _range_cutoff(rk, ref_now)

    # Flatten all steps across all conversations for rolling quota windows & range filtering
    all_steps: list[tuple[ConversationRecord, TokenStep]] = []
    for conv in scan.conversations.values():
        for st in conv.steps:
            all_steps.append((conv, st))
    all_steps.sort(key=lambda pair: (pair[1].timestamp, pair[1].step_index))

    # --- 1. Exact Rolling Usage Windows (always evaluated against ref_now) ---
    # Exact local token volumes across 5-hour and 7-day rolling windows (no estimated server-side %).
    five_h_cutoff = ref_now - timedelta(hours=5)
    one_h_cutoff = ref_now - timedelta(hours=1)
    weekly_cutoff = ref_now - timedelta(days=7)

    five_h_input = 0
    five_h_cache = 0
    five_h_cache_write = 0
    five_h_output = 0
    five_h_tokens = 0
    five_h_steps = 0
    five_h_sessions: set[str] = set()
    oldest_5h_ts: datetime | None = None

    one_h_tokens = 0
    oldest_1h_ts: datetime | None = None

    weekly_input = 0
    weekly_cache = 0
    weekly_cache_write = 0
    weekly_output = 0
    weekly_tokens = 0
    weekly_steps = 0
    weekly_sessions: set[str] = set()
    oldest_weekly_ts: datetime | None = None

    for conv, st in all_steps:
        tot_tok = st.input_tokens + st.cache_read_tokens + st.cache_write_tokens + st.output_tokens

        if st.timestamp >= five_h_cutoff:
            five_h_input += st.input_tokens
            five_h_cache += st.cache_read_tokens
            five_h_cache_write += st.cache_write_tokens
            five_h_output += st.output_tokens
            five_h_tokens += tot_tok
            five_h_steps += 1
            five_h_sessions.add(conv.conversation_id)
            if oldest_5h_ts is None or st.timestamp < oldest_5h_ts:
                oldest_5h_ts = st.timestamp

        if st.timestamp >= one_h_cutoff:
            one_h_tokens += tot_tok
            if oldest_1h_ts is None or st.timestamp < oldest_1h_ts:
                oldest_1h_ts = st.timestamp

        if st.timestamp >= weekly_cutoff:
            weekly_input += st.input_tokens
            weekly_cache += st.cache_read_tokens
            weekly_cache_write += st.cache_write_tokens
            weekly_output += st.output_tokens
            weekly_tokens += tot_tok
            weekly_steps += 1
            weekly_sessions.add(conv.conversation_id)
            if oldest_weekly_ts is None or st.timestamp < oldest_weekly_ts:
                oldest_weekly_ts = st.timestamp

    # Token burn rate (tok/min) over last 60 minutes (fallback to 5h window)
    if one_h_tokens > 0 and oldest_1h_ts is not None:
        elapsed_min = max(5.0, (ref_now - oldest_1h_ts).total_seconds() / 60.0)
        burn_tok_per_min = one_h_tokens / elapsed_min
    elif five_h_tokens > 0 and oldest_5h_ts is not None:
        elapsed_min = max(15.0, (ref_now - oldest_5h_ts).total_seconds() / 60.0)
        burn_tok_per_min = five_h_tokens / elapsed_min
    else:
        burn_tok_per_min = 0.0

    oldest_5h_drops_sec = (
        max(0, int((oldest_5h_ts + timedelta(hours=5) - ref_now).total_seconds()))
        if oldest_5h_ts is not None
        else 0
    )
    oldest_weekly_drops_sec = (
        max(0, int((oldest_weekly_ts + timedelta(days=7) - ref_now).total_seconds()))
        if oldest_weekly_ts is not None
        else 0
    )
    weekly_elapsed_days = (
        max(1.0, (ref_now - oldest_weekly_ts).total_seconds() / 86400.0)
        if oldest_weekly_ts is not None
        else 1.0
    )
    avg_tok_per_day = weekly_tokens / weekly_elapsed_days if weekly_tokens > 0 else 0.0

    # --- 2. Range-Filtered Totals, Token Types, Models, Timeline, Workspaces ---
    tot_input = 0
    tot_cache = 0
    tot_cache_write = 0
    tot_output = 0
    tot_input_cost = 0.0
    tot_cache_cost = 0.0
    tot_cache_write_cost = 0.0
    tot_output_cost = 0.0
    tot_cost = 0.0
    tot_uncached_equiv = 0.0
    range_steps = 0
    unpriced_models: set[str] = set()
    active_conv_ids: set[str] = set()
    range_prompts = 0

    model_agg: dict[str, dict] = {}
    ws_agg: dict[str, dict] = {}
    timeline_buckets: dict[str, dict] = {}

    use_hourly = rk in ("5h", "24h")
    # Pre-seed timeline buckets for continuous charts
    if rk == "5h":
        for h in range(5, -1, -1):
            bdt = (local_now - timedelta(hours=h)).replace(minute=0, second=0, microsecond=0)
            key = bdt.strftime("%Y-%m-%d %H:00")
            timeline_buckets[key] = {
                "key": key,
                "label": bdt.strftime("%H:00"),
                "input_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "cost": 0.0,
                "steps": 0,
            }
    elif rk == "24h":
        for h in range(23, -1, -1):
            bdt = (local_now - timedelta(hours=h)).replace(minute=0, second=0, microsecond=0)
            key = bdt.strftime("%Y-%m-%d %H:00")
            timeline_buckets[key] = {
                "key": key,
                "label": bdt.strftime("%H:00"),
                "input_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "cost": 0.0,
                "steps": 0,
            }
    elif rk in ("7d", "30d"):
        days = 7 if rk == "7d" else 30
        for d in range(days - 1, -1, -1):
            bdt = (local_now - timedelta(days=d)).date()
            key = bdt.isoformat()
            timeline_buckets[key] = {
                "key": key,
                "label": bdt.strftime("%b %d"),
                "input_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "cost": 0.0,
                "steps": 0,
            }

    for conv, st in all_steps:
        if cutoff is not None and st.timestamp < cutoff:
            continue
        range_steps += 1
        active_conv_ids.add(conv.conversation_id)

        cb = calculate_cost(
            st.model,
            st.input_tokens,
            st.cache_read_tokens,
            st.output_tokens,
            catalog,
            cache_write_tokens=st.cache_write_tokens,
        )
        if not cb.priced and st.model != "unknown":
            unpriced_models.add(st.model)

        tot_input += st.input_tokens
        tot_cache += st.cache_read_tokens
        tot_cache_write += st.cache_write_tokens
        tot_output += st.output_tokens
        tot_input_cost += cb.input_cost
        tot_cache_cost += cb.cache_read_cost
        tot_cache_write_cost += cb.cache_write_cost
        tot_output_cost += cb.output_cost
        tot_cost += cb.total_cost
        tot_uncached_equiv += cb.uncached_equivalent_cost

        step_total_tokens = st.input_tokens + st.cache_read_tokens + st.cache_write_tokens + st.output_tokens

        # Per-model
        m = st.model
        if m not in model_agg:
            spec = catalog.get(m)
            model_agg[m] = {
                "id": m,
                "label": spec.label if spec else prettify_model_name(m),
                "family": spec.family if spec else ("claude" if "claude" in m else "gemini" if "gemini" in m else "other"),
                "context_limit": context_limit_for_model(m, catalog),
                "steps": 0,
                "input_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "input_cost": 0.0,
                "cache_read_cost": 0.0,
                "cache_write_cost": 0.0,
                "output_cost": 0.0,
                "total_cost": 0.0,
                "_uncached_equiv": 0.0,
                "cache_savings": 0.0,
                "priced": cb.priced,
            }
        ma = model_agg[m]
        ma["steps"] += 1
        ma["input_tokens"] += st.input_tokens
        ma["cache_read_tokens"] += st.cache_read_tokens
        ma["cache_write_tokens"] += st.cache_write_tokens
        ma["output_tokens"] += st.output_tokens
        ma["total_tokens"] += step_total_tokens
        ma["input_cost"] += cb.input_cost
        ma["cache_read_cost"] += cb.cache_read_cost
        ma["cache_write_cost"] += cb.cache_write_cost
        ma["output_cost"] += cb.output_cost
        ma["total_cost"] += cb.total_cost
        ma["_uncached_equiv"] += cb.uncached_equivalent_cost

        # Per-workspace (keep distinct names during aggregation, anonymize after ranking)
        ws_name = conv.workspace
        if ws_name not in ws_agg:
            ws_agg[ws_name] = {
                "name": ws_name,
                "sessions": set(),
                "steps": 0,
                "input_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "cost": 0.0,
            }
        wa = ws_agg[ws_name]
        wa["sessions"].add(conv.conversation_id)
        wa["steps"] += 1
        wa["input_tokens"] += st.input_tokens
        wa["cache_read_tokens"] += st.cache_read_tokens
        wa["cache_write_tokens"] += st.cache_write_tokens
        wa["output_tokens"] += st.output_tokens
        wa["total_tokens"] += step_total_tokens
        wa["cost"] += cb.total_cost

        # Timeline bucket
        st_local = st.timestamp.astimezone(local_tz)
        if use_hourly:
            bkey = st_local.strftime("%Y-%m-%d %H:00")
            blabel = st_local.strftime("%H:00")
        else:
            bkey = st_local.date().isoformat()
            blabel = st_local.strftime("%b %d")
        if bkey not in timeline_buckets:
            timeline_buckets[bkey] = {
                "key": bkey,
                "label": blabel,
                "input_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "cost": 0.0,
                "steps": 0,
            }
        tb = timeline_buckets[bkey]
        tb["input_tokens"] += st.input_tokens
        tb["cache_read_tokens"] += st.cache_read_tokens
        tb["cache_write_tokens"] += st.cache_write_tokens
        tb["output_tokens"] += st.output_tokens
        tb["total_tokens"] += step_total_tokens
        tb["cost"] += cb.total_cost
        tb["steps"] += 1

    for conv in scan.conversations.values():
        if cutoff is None:
            range_prompts += conv.prompt_count
        elif conv.prompt_timestamps:
            range_prompts += sum(1 for ts in conv.prompt_timestamps if ts >= cutoff)
        elif conv.conversation_id in active_conv_ids:
            range_prompts += conv.prompt_count

    tot_cache_savings = max(0.0, tot_uncached_equiv - tot_cost)
    tot_tokens = tot_input + tot_cache + tot_cache_write + tot_output
    tot_prompt_tokens = tot_input + tot_cache + tot_cache_write
    cache_hit_rate = (tot_cache / tot_prompt_tokens * 100.0) if tot_prompt_tokens > 0 else 0.0

    # Token type breakdown
    def _type_row(key: str, label: str, tokens: int, cost: float, color: str) -> dict:
        return {
            "type": key,
            "label": label,
            "color": color,
            "tokens": tokens,
            "token_share": round((tokens / tot_tokens * 100.0) if tot_tokens > 0 else 0.0, 2),
            "cost": round(cost, 4),
            "cost_share": round((cost / tot_cost * 100.0) if tot_cost > 0 else 0.0, 2),
            "effective_per_1m": round((cost / (tokens / 1_000_000.0)) if tokens > 0 else 0.0, 3),
        }

    token_types = [
        _type_row("cache_read", "Cache Read", tot_cache, tot_cache_cost, "#22d3ee"),
        _type_row("cache_write", "Cache Write", tot_cache_write, tot_cache_write_cost, "#a855f7"),
        _type_row("input", "Input (Uncached)", tot_input, tot_input_cost, "#6366f1"),
        _type_row("output", "Output", tot_output, tot_output_cost, "#f59e0b"),
    ]

    # Finalize models list sorted by total_cost desc then total_tokens desc
    models_list = []
    for ma in model_agg.values():
        p_tok = ma["input_tokens"] + ma["cache_read_tokens"] + ma["cache_write_tokens"]
        uncached_eq = ma.pop("_uncached_equiv")
        ma["cache_hit_rate"] = round((ma["cache_read_tokens"] / p_tok * 100.0) if p_tok > 0 else 0.0, 1)
        ma["cost_share"] = round((ma["total_cost"] / tot_cost * 100.0) if tot_cost > 0 else 0.0, 2)
        ma["token_share"] = round((ma["total_tokens"] / tot_tokens * 100.0) if tot_tokens > 0 else 0.0, 2)
        ma["cache_savings"] = round(max(0.0, uncached_eq - ma["total_cost"]), 4)
        ma["input_cost"] = round(ma["input_cost"], 4)
        ma["cache_read_cost"] = round(ma["cache_read_cost"], 4)
        ma["cache_write_cost"] = round(ma["cache_write_cost"], 4)
        ma["output_cost"] = round(ma["output_cost"], 4)
        ma["total_cost"] = round(ma["total_cost"], 4)
        models_list.append(ma)
    models_list.sort(key=lambda m: (m["total_cost"], m["total_tokens"]), reverse=True)

    # Finalize workspaces list (consistent Project 1, 2... aliases when hide_projects is set)
    workspaces_list = []
    for wa in ws_agg.values():
        p_tok = wa["input_tokens"] + wa["cache_read_tokens"] + wa["cache_write_tokens"]
        workspaces_list.append(
            {
                "name": wa["name"],
                "sessions": len(wa["sessions"]),
                "steps": wa["steps"],
                "cache_write_tokens": wa["cache_write_tokens"],
                "total_tokens": wa["total_tokens"],
                "cost": round(wa["cost"], 4),
                "cost_share": round((wa["cost"] / tot_cost * 100.0) if tot_cost > 0 else 0.0, 1),
                "cache_hit_rate": round((wa["cache_read_tokens"] / p_tok * 100.0) if p_tok > 0 else 0.0, 1),
            }
        )
    workspaces_list.sort(key=lambda w: (w["cost"], w["total_tokens"]), reverse=True)
    ws_alias: dict[str, str] = {}
    if hide_projects:
        for i, w in enumerate(workspaces_list):
            alias = f"Project {i + 1}"
            ws_alias[w["name"]] = alias
            w["name"] = alias

    # Finalize timeline
    timeline = [timeline_buckets[k] for k in sorted(timeline_buckets.keys())]
    for tb in timeline:
        tb["cost"] = round(tb["cost"], 4)

    # --- 3. Conversations & Context Window Inspector (top 25 most recent with token steps) ---
    convs_with_steps = [c for c in scan.conversations.values() if c.steps]
    convs_with_steps.sort(
        key=lambda c: c.last_activity or c.steps[-1].timestamp,
        reverse=True,
    )

    conversations_payload = []
    for idx, conv in enumerate(convs_with_steps[:25]):
        last_st = conv.steps[-1]
        active_model = last_st.model
        ctx_limit = context_limit_for_model(active_model, catalog)
        current_ctx = last_st.context_tokens
        peak_ctx = max(s.context_tokens for s in conv.steps)
        current_pct = round(min(100.0, (current_ctx / ctx_limit * 100.0) if ctx_limit > 0 else 0.0), 2)
        peak_pct = round(min(100.0, (peak_ctx / ctx_limit * 100.0) if ctx_limit > 0 else 0.0), 2)

        c_inp = sum(s.input_tokens for s in conv.steps)
        c_cache = sum(s.cache_read_tokens for s in conv.steps)
        c_cw = sum(s.cache_write_tokens for s in conv.steps)
        c_out = sum(s.output_tokens for s in conv.steps)
        c_cost = sum(
            calculate_cost(
                s.model,
                s.input_tokens,
                s.cache_read_tokens,
                s.output_tokens,
                catalog,
                cache_write_tokens=s.cache_write_tokens,
            ).total_cost
            for s in conv.steps
        )
        c_prompt = c_inp + c_cache + c_cw
        c_hit = round((c_cache / c_prompt * 100.0) if c_prompt > 0 else 0.0, 1)

        # Downsample series only if > 180 points, always preserving checkpoints & endpoints
        raw_series = conv.steps
        if len(raw_series) > 180:
            stride = max(1, len(raw_series) // 160)
            sampled = [
                s
                for i, s in enumerate(raw_series)
                if i == 0 or i == len(raw_series) - 1 or s.is_checkpoint or i % stride == 0
            ]
        else:
            sampled = raw_series

        series = [
            {
                "step": s.step_index,
                "ts": _iso(s.timestamp),
                "model": s.model,
                "context_tokens": s.context_tokens,
                "input_tokens": s.input_tokens,
                "cache_read_tokens": s.cache_read_tokens,
                "cache_write_tokens": s.cache_write_tokens,
                "output_tokens": s.output_tokens,
                "is_checkpoint": s.is_checkpoint,
                "pct": round(min(100.0, (s.context_tokens / ctx_limit * 100.0) if ctx_limit > 0 else 0.0), 2),
            }
            for s in sampled
        ]

        last_ts = conv.last_activity or last_st.timestamp
        is_live = conv.not_fully_idle or ((ref_now - last_ts).total_seconds() < 600)
        status = (
            "critical"
            if current_pct >= config.context_critical_pct
            else "warn"
            if current_pct >= config.context_warn_pct
            else "ok"
        )

        title = f"Session #{idx + 1}" if hide_projects else (conv.title or f"Session {conv.conversation_id[:8]}")
        if hide_projects:
            if conv.workspace not in ws_alias:
                ws_alias[conv.workspace] = f"Project {len(ws_alias) + 1}"
            workspace = ws_alias[conv.workspace]
        else:
            workspace = conv.workspace

        conversations_payload.append(
            {
                "id": conv.conversation_id,
                "short_id": conv.conversation_id[:8],
                "title": title,
                "workspace": workspace,
                "is_subagent": conv.is_subagent,
                "agent_name": conv.agent_name,
                "is_live": is_live,
                "model": active_model,
                "model_label": catalog[active_model].label if active_model in catalog else prettify_model_name(active_model),
                "context_limit": ctx_limit,
                "current_context": current_ctx,
                "peak_context": peak_ctx,
                "headroom_tokens": max(0, ctx_limit - current_ctx),
                "current_pct": current_pct,
                "peak_pct": peak_pct,
                "status": status,
                "compactions": conv.compaction_count,
                "steps": len(conv.steps),
                "prompts": conv.prompt_count,
                "input_tokens": c_inp,
                "cache_read_tokens": c_cache,
                "cache_write_tokens": c_cw,
                "output_tokens": c_out,
                "total_tokens": c_inp + c_cache + c_cw + c_out,
                "cache_hit_rate": c_hit,
                "cost": round(c_cost, 4),
                "last_activity": _iso(last_ts),
                "series": series,
            }
        )

    plain_steps = [st for _, st in all_steps]
    primary_conv = conversations_payload[0] if conversations_payload else None

    return {
        "meta": {
            "range": rk,
            "scanned_at": _iso(scan.scanned_at),
            "now": _iso(ref_now),
            "transcript_count": scan.transcript_count,
            "total_steps_all_time": scan.step_count,
            "parse_errors": scan.parse_errors,
            "unpriced_models": sorted(unpriced_models),
            "hide_projects": hide_projects,
        },
        "config": asdict(config),
        "summary": {
            "range_steps": range_steps,
            "range_sessions": len(active_conv_ids),
            "range_prompts": range_prompts,
            "total_tokens": tot_tokens,
            "input_tokens": tot_input,
            "cache_read_tokens": tot_cache,
            "cache_write_tokens": tot_cache_write,
            "output_tokens": tot_output,
            "total_cost": round(tot_cost, 4),
            "input_cost": round(tot_input_cost, 4),
            "cache_read_cost": round(tot_cache_cost, 4),
            "cache_write_cost": round(tot_cache_write_cost, 4),
            "output_cost": round(tot_output_cost, 4),
            "uncached_equivalent_cost": round(tot_uncached_equiv, 4),
            "cache_savings": round(tot_cache_savings, 4),
            "cache_hit_rate": round(cache_hit_rate, 1),
        },
        "active_context": primary_conv,
        "windows": {
            "five_hour": {
                "tokens_used": five_h_tokens,
                "input_tokens": five_h_input,
                "cache_read_tokens": five_h_cache,
                "cache_write_tokens": five_h_cache_write,
                "output_tokens": five_h_output,
                "steps": five_h_steps,
                "sessions": len(five_h_sessions),
                "burn_tok_per_min": round(burn_tok_per_min, 1),
                "oldest_drops_in_seconds": oldest_5h_drops_sec,
                "bucket_minutes": 10,
                "buckets": _window_buckets(plain_steps, five_h_cutoff, timedelta(minutes=10), 30),
            },
            "weekly": {
                "tokens_used": weekly_tokens,
                "input_tokens": weekly_input,
                "cache_read_tokens": weekly_cache,
                "cache_write_tokens": weekly_cache_write,
                "output_tokens": weekly_output,
                "steps": weekly_steps,
                "sessions": len(weekly_sessions),
                "avg_tok_per_day": round(avg_tok_per_day, 1),
                "oldest_drops_in_seconds": oldest_weekly_drops_sec,
                "bucket_minutes": 180,
                "buckets": _window_buckets(plain_steps, weekly_cutoff, timedelta(hours=3), 56),
            },
        },
        "token_types": token_types,
        "models": models_list,
        "timeline": timeline,
        "workspaces": workspaces_list,
        "conversations": conversations_payload,
    }
