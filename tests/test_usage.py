"""Unit tests for Antigravity Usage scanner, pricing, metrics, server, and CLI."""

from __future__ import annotations

import json
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from antigravity_usage.cli import main as cli_main
from antigravity_usage.config import DashboardConfig
from antigravity_usage.metrics import compute_dashboard_data
from antigravity_usage.pricing import (
    calculate_cost,
    context_limit_for_model,
    load_custom_prices,
    normalize_model,
)
from antigravity_usage.scan import AntigravityScanner
from antigravity_usage.server import DashboardState, create_server


class TestPricing(unittest.TestCase):
    def test_normalize_effort_and_date_suffixes(self) -> None:
        self.assertEqual(normalize_model("gemini-4-neon-high"), "gemini-4-neon")
        self.assertEqual(normalize_model("gemini-4-hydrogen-xhigh"), "gemini-4-hydrogen")
        self.assertEqual(normalize_model("claude-opus-5-5-medium"), "claude-opus-5-5")
        self.assertEqual(normalize_model("claude-sonnet-4-5-20250929"), "claude-sonnet-4-5")
        self.assertEqual(normalize_model("unknown-future-model-99"), "unknown-future-model-99")

    def test_cost_and_cache_savings(self) -> None:
        # gemini-4-neon (2026-12 unified): $2.50/M in, $0.25/M cache, $15.00/M out
        cb = calculate_cost("gemini-4-neon-high", 100_000, 900_000, 10_000)
        self.assertTrue(cb.priced)
        self.assertAlmostEqual(cb.input_cost, 0.25, places=6)
        self.assertAlmostEqual(cb.cache_read_cost, 0.225, places=6)
        self.assertAlmostEqual(cb.output_cost, 0.15, places=6)
        self.assertAlmostEqual(cb.total_cost, 0.625, places=6)
        # Uncached: 1M input ($2.50) + 10k out ($0.15) = $2.65 -> savings = $2.025
        self.assertAlmostEqual(cb.cache_savings, 2.025, places=6)

    def test_claude_aligned_and_long_context_pricing(self) -> None:
        # claude-opus-5-5: $4/M in, $0.20/M cache, $20/M out
        cb_opus = calculate_cost("claude-opus-5-5-medium", 1_000_000, 0, 100_000)
        self.assertTrue(cb_opus.priced)
        self.assertAlmostEqual(cb_opus.total_cost, 6.0, places=6)

        # claude-haiku-5-5: <=100K standard vs >100K long-context tier
        cb_short = calculate_cost("claude-haiku-5-5", 100_000, 0, 100_000)
        cb_long = calculate_cost("claude-haiku-5-5", 100_001, 0, 100_000)
        self.assertAlmostEqual(cb_short.total_cost, 0.06, places=6)
        self.assertAlmostEqual(cb_long.total_cost, 0.3000005, places=6)

    def test_custom_prices_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "prices.json"
            p.write_text(
                json.dumps({"my-custom-model": {"input": 2.0, "cache_read": 0.2, "output": 8.0, "context_limit": 512000}}),
                encoding="utf-8",
            )
            specs = load_custom_prices(p)
            cb = calculate_cost("my-custom-model", 500_000, 0, 250_000, specs)
            self.assertTrue(cb.priced)
            self.assertAlmostEqual(cb.total_cost, 3.0, places=6)
            self.assertEqual(context_limit_for_model("my-custom-model", specs), 512_000)


class TestScannerAndMetrics(unittest.TestCase):
    def _build_fixture(self, root: Path, now: datetime) -> None:
        conv_id = "conv-1111-2222"
        logs_dir = root / "brain" / conv_id / ".system_generated" / "logs"
        logs_dir.mkdir(parents=True)

        t1 = (now - timedelta(minutes=30)).isoformat().replace("+00:00", "Z")
        t2 = (now - timedelta(minutes=20)).isoformat().replace("+00:00", "Z")
        t3 = (now - timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
        t4 = (now - timedelta(minutes=5)).isoformat().replace("+00:00", "Z")

        records = [
            {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": t1},
            {
                "step_index": 1,
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "created_at": t1,
                "model": "gemini-4-neon-high",
                "input_tokens": 50_000,
                "cache_read_tokens": 0,
                "output_tokens": 1_000,
            },
            # Duplicate step_index=1 should be ignored
            {
                "step_index": 1,
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "created_at": t1,
                "model": "gemini-4-neon-high",
                "input_tokens": 50_000,
                "cache_read_tokens": 0,
                "output_tokens": 1_000,
            },
            {
                "step_index": 2,
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "created_at": t2,
                "model": "gemini-4-neon-high",
                "input_tokens": 10_000,
                "cache_read_tokens": 50_000,
                "output_tokens": 2_000,
            },
            # CHECKPOINT without model should inherit gemini-4-neon
            {
                "step_index": 3,
                "source": "SYSTEM",
                "type": "CHECKPOINT",
                "created_at": t3,
                "input_tokens": 5_000,
                "cache_read_tokens": 60_000,
                "output_tokens": 1_500,
            },
            # Post-compaction step drops context window to 20,000
            {
                "step_index": 4,
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "created_at": t4,
                "model": "gemini-4-neon-high",
                "input_tokens": 20_000,
                "cache_read_tokens": 0,
                "output_tokens": 500,
            },
        ]
        (logs_dir / "transcript.jsonl").write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

        con = sqlite3.connect(root / "conversation_summaries.db")
        con.execute(
            """
            CREATE TABLE conversation_summaries (
                conversation_id text PRIMARY KEY,
                title text,
                workspace_uris text,
                parent_conversation_id text,
                nesting_depth integer,
                agent_name text,
                not_fully_idle numeric
            )
            """
        )
        con.execute(
            "INSERT INTO conversation_summaries VALUES (?, ?, ?, '', 0, '', 1)",
            (conv_id, "Test Pipeline", json.dumps(["file:///Users/dev/my-repo"])),
        )
        con.commit()
        con.close()

    def test_scan_dedup_checkpoint_and_context_metrics(self) -> None:
        now = datetime(2026, 11, 26, 18, 0, 0, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._build_fixture(root, now)
            scanner = AntigravityScanner(root)
            scan = scanner.scan()

            self.assertEqual(scan.transcript_count, 1)
            self.assertEqual(scan.step_count, 4)  # Duplicate step 1 skipped
            self.assertEqual(scan.parse_errors, 0)

            cfg = DashboardConfig()
            data = compute_dashboard_data(scan, cfg, range_key="5h", now=now)

            # Totals: input=85k, cache=110k, output=5k -> total=200k
            s = data["summary"]
            self.assertEqual(s["input_tokens"], 85_000)
            self.assertEqual(s["cache_read_tokens"], 110_000)
            self.assertEqual(s["output_tokens"], 5_000)
            self.assertEqual(s["total_tokens"], 200_000)
            self.assertGreater(s["total_cost"], 0.0)
            self.assertGreater(s["cache_savings"], 0.0)

            # Active context window: post-compaction = 20,000, peak = 65,000 (step 3 checkpoint)
            ctx = data["active_context"]
            self.assertIsNotNone(ctx)
            self.assertEqual(ctx["workspace"], "my-repo")
            self.assertEqual(ctx["current_context"], 20_000)
            self.assertEqual(ctx["peak_context"], 65_000)
            self.assertEqual(ctx["compactions"], 1)
            self.assertEqual(ctx["context_limit"], 1_000_000)

            # Exact 5H & 7D rolling windows (no estimated server-side quota %)
            self.assertNotIn("quota", data)
            self.assertNotIn("plan_presets", data)
            w = data["windows"]
            fh = w["five_hour"]
            wk = w["weekly"]
            self.assertEqual(fh["tokens_used"], 200_000)
            self.assertEqual(fh["input_tokens"], 85_000)
            self.assertEqual(fh["cache_read_tokens"], 110_000)
            self.assertEqual(fh["output_tokens"], 5_000)
            self.assertEqual(fh["steps"], 4)
            self.assertEqual(fh["sessions"], 1)
            self.assertGreater(fh["burn_tok_per_min"], 0.0)
            self.assertEqual(wk["tokens_used"], 200_000)
            self.assertEqual(wk["steps"], 4)
            self.assertEqual(wk["sessions"], 1)

            # Token types & models
            self.assertEqual(len(data["token_types"]), 3)
            self.assertEqual(len(data["models"]), 1)
            self.assertEqual(data["models"][0]["id"], "gemini-4-neon")

    def test_live_server_and_snapshot_cli(self) -> None:
        now = datetime.now(timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._build_fixture(root, now)

            # Test CLI --snapshot
            snap_path = root / "snap.html"
            rc = cli_main(["--antigravity-dir", str(root), "--snapshot", str(snap_path)])
            self.assertEqual(rc, 0)
            html = snap_path.read_text(encoding="utf-8")
            self.assertIn("Antigravity Usage", html)
            self.assertIn("my-repo", html)

            # Test live HTTP server
            scanner = AntigravityScanner(root)
            state = DashboardState(scanner, DashboardConfig(), load_custom_prices(None), config_path=root / "cfg.json")
            srv = create_server("127.0.0.1", 0, state, default_range="7d")
            port = srv.server_address[1]
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/data?range=7d", timeout=3) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(payload["summary"]["total_tokens"], 200_000)
                self.assertEqual(payload["windows"]["five_hour"]["tokens_used"], 200_000)

                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/config",
                    data=json.dumps({"context_warn_pct": 65, "context_critical_pct": 80, "refresh_seconds": 10}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=3) as resp:
                    updated = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(updated["context_warn_pct"], 65.0)
                self.assertEqual(updated["context_critical_pct"], 80.0)
                self.assertEqual(updated["refresh_seconds"], 10)

                # Cross-origin POST must be rejected (CSRF protection)
                bad_origin = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/config",
                    data=json.dumps({"refresh_seconds": 3}).encode("utf-8"),
                    headers={"Content-Type": "application/json", "Origin": "https://evil.example"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx_err:
                    urllib.request.urlopen(bad_origin, timeout=3)
                self.assertEqual(ctx_err.exception.code, 403)
                ctx_err.exception.close()

                # Non-JSON Content-Type rejected
                bad_ctype = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/config",
                    data=b'{"refresh_seconds": 3}',
                    headers={"Content-Type": "text/plain"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx_err2:
                    urllib.request.urlopen(bad_ctype, timeout=3)
                self.assertEqual(ctx_err2.exception.code, 415)
                ctx_err2.exception.close()

                # Out-of-range / Infinity values ignored safely
                bad_vals = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/config",
                    data=b'{"context_warn_pct": 1e999, "refresh_seconds": 99999}',
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(bad_vals, timeout=3) as resp:
                    kept = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(kept["context_warn_pct"], 65.0)
                self.assertEqual(kept["refresh_seconds"], 10)
            finally:
                srv.shutdown()
                srv.server_close()

    def test_hide_projects_preserves_distinct_aliases_and_range_prompts(self) -> None:
        now = datetime(2026, 12, 1, 18, 0, 0, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._build_fixture(root, now)
            # Add a second workspace + an old prompt outside 5h
            conv2 = "conv-3333-4444"
            logs2 = root / "brain" / conv2 / ".system_generated" / "logs"
            logs2.mkdir(parents=True)
            t_old = (now - timedelta(days=3)).isoformat().replace("+00:00", "Z")
            t_new = (now - timedelta(minutes=2)).isoformat().replace("+00:00", "Z")
            recs = [
                {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": t_old},
                {"step_index": 1, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": t_new},
                {
                    "step_index": 2,
                    "source": "MODEL",
                    "type": "PLANNER_RESPONSE",
                    "created_at": t_new,
                    "model": "gemini-4-neon-high",
                    "input_tokens": 10_000,
                    "cache_read_tokens": 0,
                    "output_tokens": 500,
                },
            ]
            (logs2 / "transcript.jsonl").write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")
            con = sqlite3.connect(root / "conversation_summaries.db")
            con.execute(
                "INSERT INTO conversation_summaries VALUES (?, ?, ?, '', 0, '', 0)",
                (conv2, "Second Project", json.dumps(["file:///Users/dev/other-repo"])),
            )
            con.commit()
            con.close()

            scan = AntigravityScanner(root).scan()
            data_5h = compute_dashboard_data(scan, DashboardConfig(), range_key="5h", hide_projects=True, now=now)
            # Only 2 prompts fell inside the 5h window (1 in conv-1, 1 recent in conv-2; old 3d prompt excluded)
            self.assertEqual(data_5h["summary"]["range_prompts"], 2)
            ws_names = [w["name"] for w in data_5h["workspaces"]]
            self.assertEqual(ws_names, ["Project 1", "Project 2"])
            self.assertNotIn("my-repo", json.dumps(data_5h))
            self.assertNotIn("other-repo", json.dumps(data_5h))


if __name__ == "__main__":
    unittest.main()
