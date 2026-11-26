# Antigravity Usage

**Real-time local telemetry dashboard for Google Antigravity** — track your active **context window**, **remaining usage & quota runway**, **API-equivalent costs**, and **token breakdown by type and model** without sending a single byte off your machine.

<p align="center">
  <img src="assets/demo.gif" alt="Antigravity Usage presentation preview" width="760">
</p>

> Zero external Python dependencies (Python 3.10+ stdlib only) · 100% local · Reads `~/.gemini/antigravity` directly · Dark & Light themes · Live 5s auto-refresh, terminal `--status`, and offline HTML `--snapshot`.

---

## What It Tracks

| Metric | What You See |
| --- | --- |
| **Context Window Inspector** | Live context fill (`input + cache_read` tokens vs model limit), headroom left, warn/critical thresholds, and a per-step **context growth & compaction timeline** with `CHECKPOINT` drop markers. |
| **Remaining Usage & Quota Runway** | Token-based **5-hour rolling window** (% left, tokens remaining, reset countdown, `tok/min` burn rate & runway) plus **7-day rolling weekly cap** (Free tier is weekly-only; never monthly or API-dollar based). |
| **API-Equivalent Costs** | Total, hourly, daily, per-model, per-workspace, and per-session API list-price estimates, plus **Prompt Cache Savings** (what the same workload would have cost uncached). |
| **Token Breakdown by Type** | Interactive donut & table comparing **Cache Read**, **Input (Uncached)**, and **Output** by token share, cost share, and effective `$/1M` rate. |
| **Model Breakdown** | Stacked bar chart & table across Gemini 4 (`Neon`, `Hydrogen`, `Carbon`, `Argon`, `Pro`, `Flash`), Gemini 3/2.5, and Claude models (`Opus 5.5`, `Sonnet 4.6`, etc.) with context limits and cache hit rates. |
| **Workspaces & Sessions** | Per-project spend/volume plus a clickable **Recent Conversations** list that loads any session straight into the Context Window Inspector. |

---

## Quick Start

### Run directly without installing (via `uvx`)

```bash
uvx --from git+https://github.com/andreagiro102-blip/antigravity-usage antigravity-usage
```

### Or clone and run with Python 3.10+ (zero dependencies)

```bash
git clone https://github.com/andreagiro102-blip/antigravity-usage.git
cd antigravity-usage
python -m antigravity_usage
```

This starts a local server at **`http://127.0.0.1:8765`** and opens the live dashboard in your default browser. Modified transcripts are re-scanned incrementally every 5 seconds using `(mtime, size)` caching.

---

## Dashboard Preview

<p align="center">
  <img src="assets/dashboard.png" alt="Antigravity Usage full dashboard screenshot" width="900">
</p>

*(Full 1080p presentation video available in [`assets/demo.mp4`](assets/demo.mp4). All screenshots and demos are generated from synthetic logs via `demo/make_demo_logs.py`.)*

---

## CLI Modes & Flags

### 1. Live Web Dashboard (default)
```bash
antigravity-usage                     # Starts on http://127.0.0.1:8765 and opens browser
antigravity-usage --port 9090 --range 24h --no-open
```

### 2. Instant Terminal Summary (`--status`)
```bash
antigravity-usage --status
```
```text
Antigravity Usage v0.1.0  |  Range: 7D  |  Plan: Antigravity Pro
========================================================================
Context Window : [##----------------------]  10.0%  (100.1K / 1.00M)
  Session      : Refactor streaming SSE pipeline  (Gemini 4 Neon, 2 compactions)
------------------------------------------------------------------------
5H Quota Left  : [#################-------]  72.8% left  (6.81M / 25.00M tok, resets in 35m)
7D Weekly Left : [################--------]  64.8% left  (42.29M / 120.00M tok, resets in 1d 4h)
------------------------------------------------------------------------
API-Equiv Cost : $31.90  (Cache saved $76.92 | 90.5% cache hit)
Total Tokens   : 42.29M  (633 steps across 27 sessions)

Tokens by Type:
  Cache Read            37.36M ( 88.3%)   $    8.55 ( 26.8%)
  Input (Uncached)       3.93M (  9.3%)   $    9.42 ( 29.5%)
  Output                 1.00M (  2.4%)   $   13.93 ( 43.7%)
```

### 3. Self-Contained Offline HTML Snapshot (`--snapshot`)
Precomputes all 5 time windows (`5H`, `24H`, `7D`, `30D`, `ALL`) into a single portable HTML file with zero external network requests:
```bash
antigravity-usage --snapshot usage-report.html
```

### 4. JSON Export (`--json`)
```bash
antigravity-usage --json --range 30d > usage.json
```

### All Options

| Flag | Description |
| --- | --- |
| `--range {5h,24h,7d,30d,all}` | Initial time range (default: `7d`) |
| `--port PORT` | Local HTTP server port (default: `8765`) |
| `--host HOST` | Bind address (default: `127.0.0.1`) |
| `--no-open` | Start server without opening the browser |
| `--status` | Print a concise terminal summary and exit |
| `--json` | Output full metrics JSON to stdout and exit |
| `--snapshot PATH` | Export a self-contained offline HTML dashboard |
| `--plan {free,pro,ultra,custom}` | Apply a quota preset for remaining-usage tracking |
| `--5h-token-limit N` | Override 5-hour rolling token cap (`0` = weekly-only) |
| `--weekly-token-limit N` | Override 7-day rolling weekly token cap |
| `--prices PATH` | JSON file with custom per-1M model prices & context limits |
| `--hide-projects` | Anonymize workspace names and session titles |
| `--antigravity-dir PATH` | Override Antigravity data dir (default: `~/.gemini/antigravity`) |

---

## How It Works

1. **Reads local Antigravity logs** in `~/.gemini/antigravity/brain/<conversation-id>/.system_generated/logs/transcript.jsonl` (falling back to `transcript_full.jsonl`) and enriches workspace/title/live status from `conversation_summaries.db` in **read-only SQLite mode**.
2. **Exact context window tracking**: Antigravity records uncached `input_tokens` and `cache_read_tokens` as disjoint counts on every `PLANNER_RESPONSE` and `CHECKPOINT` step, so `input_tokens + cache_read_tokens` gives the exact active prompt context size at each turn — including compaction drops when `/compact` or automatic checkpointing runs.
3. **Deduplication & checkpoint attribution**: Repeated `(conversation_id, step_index)` entries are deduplicated, and `CHECKPOINT` compaction steps (which omit `model`) are attributed to the conversation's active model.
4. **Local token-based quota tracking**: Antigravity quotas operate on a **5-hour rolling window** (Pro/Ultra) and a **7-day weekly ceiling** (all tiers; Free is weekly-only) — never monthly or API-dollar budgets. Because exact server-side caps are not exposed locally, remaining usage is tracked against configurable token presets (`Free`, `Pro`, `Ultra`, or `Custom`) persisted in `~/.antigravity-usage/config.json`, while API-equivalent cost is calculated separately for spend analysis.

---

## Try With Synthetic Demo Data

Want to test the dashboard without touching your own logs?

```bash
python demo/make_demo_logs.py ./demo-data
python -m antigravity_usage --antigravity-dir ./demo-data
```

## Run Tests

```bash
python -m unittest discover -s tests -t . -v
```

## Privacy

- **100% local**: binds to `127.0.0.1` by default, makes zero outbound requests, and never loads external fonts or CDNs.
- **No prompt text stored or displayed**: only numeric token counts, timestamps, model IDs, and workspace folder names (anonymizable with `--hide-projects`).

## License

[MIT](LICENSE)
