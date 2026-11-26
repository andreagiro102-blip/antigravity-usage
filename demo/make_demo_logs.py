"""Generate realistic, 100% synthetic Antigravity transcripts for demos and screenshots.

Usage:
    python demo/make_demo_logs.py /path/to/demo_antigravity_dir
"""

from __future__ import annotations

import argparse
import json
import random
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

WORKSPACES = [
    ("orbit-api", "file:///Users/dev/projects/orbit-api"),
    ("telemetry-ui", "file:///Users/dev/projects/telemetry-ui"),
    ("edge-worker", "file:///Users/dev/projects/edge-worker"),
    ("ml-pipeline", "file:///Users/dev/projects/ml-pipeline"),
    ("docs-engine", "file:///Users/dev/projects/docs-engine"),
]

MODELS = [
    ("gemini-4-neon-high", 0.42),
    ("gemini-4-hydrogen-medium", 0.20),
    ("gemini-4-carbon-medium", 0.14),
    ("claude-sonnet-4-6", 0.12),
    ("claude-opus-5-5-medium", 0.07),
    ("gemini-4-flash-low", 0.05),
]

SESSION_TITLES = [
    "Refactor streaming SSE pipeline & backpressure",
    "Context window telemetry & compaction metrics",
    "Migrate auth middleware to JWT v2",
    "Optimize SQLite FTS5 query planner",
    "Build interactive SVG chart tooltips",
    "Add zero-downtime worker pool drain",
    "Debug WebSocket reconnect storm under load",
    "Implement token cost estimator & cache savings",
    "Write integration tests for batch ingestion",
    "Profile memory usage in vector indexer",
    "Add dark/light theme tokens to design system",
    "Fix race condition in incremental file watcher",
]


def _weighted_model(rng: random.Random) -> str:
    r = rng.random()
    acc = 0.0
    for name, w in MODELS:
        acc += w
        if r <= acc:
            return name
    return MODELS[0][0]


def _write_conversation(
    brain_dir: Path,
    conv_id: str,
    model: str,
    start_ts: datetime,
    num_steps: int,
    rng: random.Random,
    with_compactions: int = 0,
) -> tuple[datetime, int]:
    log_dir = brain_dir / conv_id / ".system_generated" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    t_path = log_dir / "transcript.jsonl"

    cur_ts = start_ts
    ctx = rng.randint(14_000, 28_000)
    compact_at: set[int] = set()
    if with_compactions > 0 and num_steps >= 14:
        interval = num_steps // (with_compactions + 1)
        for c in range(1, with_compactions + 1):
            compact_at.add(interval * c)

    step_idx = 0
    lines: list[str] = []

    for i in range(num_steps):
        if i == 0 or (i % 7 == 0):
            lines.append(
                json.dumps(
                    {
                        "step_index": step_idx,
                        "source": "USER_EXPLICIT",
                        "type": "USER_INPUT",
                        "status": "DONE",
                        "created_at": cur_ts.isoformat().replace("+00:00", "Z"),
                        "content": "Synthetic demo prompt",
                    }
                )
            )
            step_idx += 1
            cur_ts += timedelta(seconds=rng.randint(3, 12))

        if i in compact_at:
            # Emit a realistic CHECKPOINT compaction step that drops context sharply
            new_in = rng.randint(2_500, 5_500)
            out_tok = rng.randint(2_000, 3_800)
            lines.append(
                json.dumps(
                    {
                        "step_index": step_idx,
                        "source": "SYSTEM",
                        "type": "CHECKPOINT",
                        "status": "DONE",
                        "created_at": cur_ts.isoformat().replace("+00:00", "Z"),
                        "input_tokens": new_in,
                        "cache_read_tokens": ctx,
                        "output_tokens": out_tok,
                    }
                )
            )
            step_idx += 1
            cur_ts += timedelta(seconds=rng.randint(8, 22))
            ctx = rng.randint(16_000, 26_000)
            continue

        if i == 0 or (i - 1) in compact_at:
            inp_tok = ctx
            cache_tok = 0
        else:
            delta = rng.randint(2_200, 8_400)
            cache_tok = ctx
            inp_tok = delta
            ctx += delta

        out_tok = rng.randint(180, 2_900)
        lines.append(
            json.dumps(
                {
                    "step_index": step_idx,
                    "source": "MODEL",
                    "type": "PLANNER_RESPONSE",
                    "status": "DONE",
                    "created_at": cur_ts.isoformat().replace("+00:00", "Z"),
                    "model": model,
                    "input_tokens": inp_tok,
                    "cache_read_tokens": cache_tok,
                    "output_tokens": out_tok,
                }
            )
        )
        step_idx += 1
        cur_ts += timedelta(seconds=rng.randint(14, 58))

    t_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return cur_ts, step_idx


def generate_demo_data(out_dir: Path, seed: int = 42, now: datetime | None = None) -> dict:
    rng = random.Random(seed)
    ref_now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    brain_dir = out_dir / "brain"
    brain_dir.mkdir(parents=True, exist_ok=True)

    db_path = out_dir / "conversation_summaries.db"
    if db_path.exists():
        db_path.unlink()

    con = sqlite3.connect(db_path)
    cur = con.cursor()
    cur.execute(
        """
        CREATE TABLE conversation_summaries (
            conversation_id text PRIMARY KEY,
            title text NOT NULL DEFAULT "",
            workspace_uris text NOT NULL,
            parent_conversation_id text NOT NULL DEFAULT "",
            nesting_depth integer NOT NULL DEFAULT 0,
            agent_name text NOT NULL DEFAULT "",
            not_fully_idle numeric NOT NULL DEFAULT false,
            last_modified_time datetime NOT NULL
        )
        """
    )

    total_convs = 0

    def add_conv(
        title: str,
        ws_uri: str,
        model: str,
        start_ts: datetime,
        steps: int,
        compactions: int = 0,
        active: bool = False,
        subagent: bool = False,
    ) -> None:
        nonlocal total_convs
        cid = str(uuid.UUID(int=rng.getrandbits(128), version=4))
        end_ts, _ = _write_conversation(brain_dir, cid, model, start_ts, steps, rng, with_compactions=compactions)
        cur.execute(
            """
            INSERT INTO conversation_summaries
            (conversation_id, title, workspace_uris, parent_conversation_id, nesting_depth, agent_name, not_fully_idle, last_modified_time)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cid,
                title,
                json.dumps([ws_uri]),
                "parent-demo" if subagent else "",
                1 if subagent else 0,
                "research" if subagent else "",
                1 if active else 0,
                end_ts.isoformat(),
            ),
        )
        total_convs += 1

    # 1. Flagship live active conversation right now with 2 compactions (great sawtooth curve!)
    add_conv(
        title="Refactor streaming SSE pipeline & backpressure",
        ws_uri=WORKSPACES[0][1],
        model="gemini-4-neon-high",
        start_ts=ref_now - timedelta(minutes=52),
        steps=48,
        compactions=2,
        active=True,
    )

    # 2. Recent active sessions in the last 4 hours (fills 5H rolling quota nicely ~38% used)
    recent_specs = [
        ("Context window telemetry & compaction metrics", WORKSPACES[1][1], "gemini-4-hydrogen-medium", 145, 26, 1),
        ("Build interactive SVG chart tooltips", WORKSPACES[1][1], "claude-sonnet-4-6", 210, 22, 1),
        ("Debug WebSocket reconnect storm under load", WORKSPACES[2][1], "gemini-4-carbon-medium", 265, 18, 0),
    ]
    for title, uri, model, mins_ago, steps, comps in recent_specs:
        add_conv(title, uri, model, ref_now - timedelta(minutes=mins_ago), steps, compactions=comps)

    # 3. Historical sessions over the last 30 days
    for day_ago in range(1, 30):
        sessions_today = rng.randint(2, 5)
        for _ in range(sessions_today):
            hour = rng.choice([9, 10, 11, 14, 15, 16, 17, 19, 21, 22])
            start = (ref_now - timedelta(days=day_ago)).replace(
                hour=hour, minute=rng.randint(0, 50), second=0, microsecond=0
            )
            ws_name, ws_uri = rng.choice(WORKSPACES)
            model = _weighted_model(rng)
            steps = rng.randint(12, 34)
            comps = 1 if steps >= 24 and rng.random() < 0.6 else 0
            title = rng.choice(SESSION_TITLES)
            add_conv(title, ws_uri, model, start, steps, compactions=comps, subagent=rng.random() < 0.12)

    con.commit()
    con.close()
    return {"output_dir": str(out_dir), "conversations": total_convs}


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate synthetic Antigravity logs for demo/testing.")
    parser.add_argument("output_dir", type=Path, help="Target directory for synthetic Antigravity data")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    args = parser.parse_args()
    info = generate_demo_data(args.output_dir, seed=args.seed)
    print(f"Generated {info['conversations']} synthetic conversations in {info['output_dir']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
