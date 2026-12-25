# Antigravity Usage

A local dashboard for Google Antigravity. It shows how full your context window is, how many tokens you used in the last 5 hours and 7 days, and what that usage would cost at API list prices.

<p align="center">
  <img src="assets/demo.gif" alt="The dashboard updating while a session runs" width="840">
</p>

It needs Python 3.10 or newer and nothing else.

## Quick start

Run it with `uvx`:

```bash
uvx --from git+https://github.com/andreagiro102-blip/antigravity-usage antigravity-usage
```

Or clone it:

```bash
git clone https://github.com/andreagiro102-blip/antigravity-usage.git
cd antigravity-usage
python -m antigravity_usage
```

The dashboard opens at `http://127.0.0.1:8765` and refreshes every 5 seconds.

## Reading the page

The top of the page is three charts, one under the other:

- **Context in use.** The percentage of the model's context window taken by the latest session, and the size at every step. Dashed lines mark compactions. The number turns amber at 70% and red at 85%; you can change both in Settings. Pick another session from the list to see its history.
- **Last 5 hours.** Tokens in 10-minute bars. The left edge is what drops out of the window next.
- **Last 7 days.** The same in 3-hour bars.

Below them, "Cost and tokens" covers the time range you choose: cost and tokens over time, then tables by token type, model and workspace. Recent sessions are listed last.

The page also works on a phone-sized screen, where the tables keep only their main columns.

<p align="center">
  <img src="assets/dashboard.png" alt="The full dashboard" width="900">
</p>

The pictures use made-up data. There is also a [video](assets/demo.mp4).

## Command line

```bash
antigravity-usage --port 9090 --range 24h --no-open   # live dashboard
antigravity-usage --status                            # summary in the terminal
antigravity-usage --snapshot usage-report.html        # one HTML file with every time range, works offline
antigravity-usage --json --range 30d > usage.json     # all the numbers
```

`--status` prints:

```text
Antigravity Usage v0.1.0  |  Range: 7D
========================================================================
Context Window : [##----------------------]  10.0%  (100.1K / 1.00M)
  Session      : Refactor streaming SSE pipeline  (Gemini 4 Neon, 2 compactions)
------------------------------------------------------------------------
5H Window      :     6.81M tokens  (84 steps · 142.3K tok/min · 4 sessions)
7D Window      :    42.29M tokens  (633 steps · 6.04M/day · 27 sessions)
Official Quota : Run /usage in Antigravity for server-side % remaining
------------------------------------------------------------------------
API-Equiv Cost : $31.90  (Cache saved $76.92 | 90.5% cache hit)
Total Tokens   : 42.29M  (633 steps across 27 sessions)

Tokens by Type:
  Cache Read            37.36M ( 88.3%)   $    8.55 ( 26.8%)
  Input (Uncached)       3.93M (  9.3%)   $    9.42 ( 29.5%)
  Output                 1.00M (  2.4%)   $   13.93 ( 43.7%)
```

| Flag | Description |
| --- | --- |
| `--range {5h,24h,7d,30d,all}` | Initial time range (default: `7d`) |
| `--port PORT` | Local HTTP server port (default: `8765`) |
| `--host HOST` | Bind address (default: `127.0.0.1`) |
| `--no-open` | Start server without opening the browser |
| `--status` | Print a concise terminal summary and exit |
| `--json` | Output full metrics JSON to stdout and exit |
| `--snapshot PATH` | Export a self-contained offline HTML dashboard |
| `--prices PATH` | JSON file with custom per-1M model prices & context limits |
| `--hide-projects` | Anonymize workspace names and session titles |
| `--antigravity-dir PATH` | Override Antigravity data dir (default: `~/.gemini/antigravity`) |

## Where the numbers come from

- Token counts come from `~/.gemini/antigravity/brain/<conversation-id>/.system_generated/logs/transcript.jsonl`, or `transcript_full.jsonl` if that is missing. Titles and workspaces come from `conversation_summaries.db`, opened read-only.
- Context size is `input_tokens + cache_read_tokens`, plus cache writes when they are logged. Antigravity records them as separate counts on each step.
- Repeated steps are counted once. `CHECKPOINT` steps do not name a model, so they are counted under the model the conversation was using.
- Costs are estimates from the list prices in `pricing.py`. Use `--prices` to supply your own.
- Your remaining quota is not in any documented local file, so it is not shown. Run `/usage` in Antigravity or open Settings, then Models.

## Privacy

The server listens on `127.0.0.1` unless you change `--host`, and the program makes no outbound requests. It does not store or show prompt text. It does show session titles and workspace names; `--hide-projects` replaces them, which is useful before sharing a snapshot.

## Try it with demo data

```bash
python demo/make_demo_logs.py ./demo-data
python -m antigravity_usage --antigravity-dir ./demo-data
```

## Tests

```bash
python -m unittest discover -s tests -t . -v
```

## License

[MIT](LICENSE)
