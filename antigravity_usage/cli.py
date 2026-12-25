"""Command-line interface for Antigravity Usage."""

from __future__ import annotations

import argparse
import json
import sys
import threading
import webbrowser
from pathlib import Path

from . import __version__
from .config import load_config
from .dashboard import render_dashboard_html
from .metrics import VALID_RANGES, compute_dashboard_data
from .pricing import load_custom_prices
from .scan import AntigravityScanner, default_antigravity_dir
from .server import DashboardState, create_server, host_name


def _fmt_tokens(n: int) -> str:
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def _safe_text(s: str) -> str:
    """Replace characters unsupported by legacy console encodings (e.g. Windows cp1252)."""
    enc = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        s.encode(enc)
        return s
    except UnicodeEncodeError:
        return s.encode(enc, errors="replace").decode(enc, errors="replace")


def _bar(pct: float, width: int = 24) -> str:
    clamped = max(0.0, min(100.0, pct))
    filled = int(round((clamped / 100.0) * width))
    return "#" * filled + "-" * (width - filled)


def print_terminal_status(data: dict) -> None:
    s = data["summary"]
    w = data["windows"]
    fh = w["five_hour"]
    wk = w["weekly"]
    ctx = data["active_context"]
    rk = data["meta"]["range"].upper()

    print(f"\nAntigravity Usage v{__version__}  |  Range: {rk}")
    print("=" * 72)

    if ctx:
        print(
            f"Context Window : [{_bar(ctx['current_pct'])}] {ctx['current_pct']:5.1f}%  "
            f"({_fmt_tokens(ctx['current_context'])} / {_fmt_tokens(ctx['context_limit'])})"
        )
        print(
            _safe_text(
                f"  Session      : {ctx['title'][:42]}  ({ctx['model_label']}, {ctx['compactions']} compactions)"
            )
        )
    else:
        print("Context Window : No conversations with token telemetry found")

    print("-" * 72)
    print(
        f"5H Window      : {_fmt_tokens(fh['tokens_used']):>9} tokens  "
        f"({fh['steps']:,} steps · {_fmt_tokens(int(fh['burn_tok_per_min']))} tok/min · {fh['sessions']} sessions)"
    )
    print(
        f"7D Window      : {_fmt_tokens(wk['tokens_used']):>9} tokens  "
        f"({wk['steps']:,} steps · {_fmt_tokens(int(wk['avg_tok_per_day']))}/day · {wk['sessions']} sessions)"
    )
    print("Official Quota : Run /usage in Antigravity for server-side % remaining")

    print("-" * 72)
    print(
        f"API-Equiv Cost : ${s['total_cost']:.2f}  "
        f"(Cache saved ${s['cache_savings']:.2f} | {s['cache_hit_rate']:.1f}% cache hit)"
    )
    print(
        f"Total Tokens   : {_fmt_tokens(s['total_tokens'])}  "
        f"({s['range_steps']:,} steps across {s['range_sessions']} sessions)"
    )
    print("\nTokens by Type:")
    for t in data["token_types"]:
        print(
            f"  {t['label']:<18} {_fmt_tokens(t['tokens']):>9} ({t['token_share']:5.1f}%)   "
            f"${t['cost']:>8.2f} ({t['cost_share']:5.1f}%)"
        )

    if data["models"]:
        has_cw = any(m.get("cache_write_tokens", 0) > 0 for m in data["models"])
        print("\nTop Models:")
        for m in data["models"][:6]:
            cw_part = f"  CW:{_fmt_tokens(m['cache_write_tokens']):>7}" if has_cw else ""
            print(
                f"  {m['label']:<24} {_fmt_tokens(m['total_tokens']):>9}   "
                f"In:{_fmt_tokens(m['input_tokens']):>7}  CR:{_fmt_tokens(m['cache_read_tokens']):>8}{cw_part}  "
                f"Out:{_fmt_tokens(m['output_tokens']):>7}   ${m['total_cost']:>7.2f}"
            )
    print()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="antigravity-usage",
        description="Local real-time context window, rolling usage, and API-equivalent cost dashboard for Google Antigravity.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    p.add_argument(
        "--antigravity-dir",
        type=Path,
        default=None,
        help=f"Path to Antigravity data directory (default: {default_antigravity_dir()})",
    )
    p.add_argument(
        "--range",
        dest="range_key",
        choices=VALID_RANGES,
        default="7d",
        help="Initial time range for metrics (default: 7d)",
    )
    p.add_argument("--port", type=int, default=8765, help="Local HTTP server port (default: 8765)")
    p.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    p.add_argument(
        "--allow-host",
        action="append",
        default=[],
        metavar="NAME",
        help="Also answer to this host name, e.g. behind a proxy (repeatable; IP addresses, localhost and this computer's name always work)",
    )
    p.add_argument("--no-open", action="store_true", help="Do not automatically open the browser")
    p.add_argument("--status", action="store_true", help="Print a terminal usage summary and exit")
    p.add_argument("--json", action="store_true", help="Print the full usage metrics as JSON and exit")
    p.add_argument(
        "--snapshot",
        type=Path,
        default=None,
        help="Write a self-contained static HTML dashboard snapshot to this path and exit",
    )
    p.add_argument("--hide-projects", action="store_true", help="Anonymize workspace and session titles")
    p.add_argument("--prices", type=Path, default=None, help="Path to custom JSON model pricing overrides")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    for name in args.allow_host:
        if not host_name(name):
            parser.error(f"--allow-host expects a host name such as usage.example.com, not {name!r}")

    try:
        specs = load_custom_prices(args.prices)
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        print(f"Could not load --prices file: {exc}", file=sys.stderr)
        return 1
    cfg = load_config()

    scanner = AntigravityScanner(args.antigravity_dir)

    if args.status or args.json or args.snapshot is not None:
        scan = scanner.scan()
        data = compute_dashboard_data(
            scan=scan,
            config=cfg,
            range_key=args.range_key,
            specs=specs,
            hide_projects=args.hide_projects,
        )
        if args.json:
            print(json.dumps(data, indent=2, ensure_ascii=False))
            return 0
        if args.snapshot is not None:
            # For static snapshots, precompute all 5 ranges so switching tabs works offline!
            all_ranges = {
                rk: compute_dashboard_data(
                    scan=scan,
                    config=cfg,
                    range_key=rk,
                    specs=specs,
                    hide_projects=args.hide_projects,
                )
                for rk in VALID_RANGES
            }
            html = render_dashboard_html(
                initial_data=all_ranges,
                default_range=args.range_key,
                live_mode=False,
            )
            args.snapshot.parent.mkdir(parents=True, exist_ok=True)
            args.snapshot.write_text(html, encoding="utf-8")
            print(f"Wrote static dashboard snapshot to {args.snapshot.resolve()}")
            return 0
        print_terminal_status(data)
        return 0

    state = DashboardState(
        scanner=scanner,
        config=cfg,
        specs=specs,
        hide_projects=args.hide_projects,
    )
    server = create_server(args.host, args.port, state, default_range=args.range_key, allowed_hosts=args.allow_host)
    actual_port = server.server_address[1]
    url = f"http://{args.host}:{actual_port}/"

    print(f"Antigravity Usage v{__version__}")
    print(f"  Dashboard : {url}")
    print(f"  Data dir  : {scanner.antigravity_dir}")
    print("  Press Ctrl+C to stop.\n")

    if not args.no_open:
        threading.Timer(0.35, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0
