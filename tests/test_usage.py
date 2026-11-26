"""Unit tests for Antigravity Usage scanner, pricing, metrics, server, and CLI."""

from __future__ import annotations

import json
import sqlite3
import tempfile
import threading
import unittest
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from antigravity_usage.cli import main as cli_main
from antigravity_usage.config import QuotaConfig, apply_plan_preset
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
        # gemini-4-neon: $1.25/M in, $0.125/M cache, $10.00/M out
        cb = calculate_cost("gemini-4-neon-high", 100_000, 900_000, 10_000)
        self.assertTrue(cb.priced)
        self.assertAlmostEqual(cb.input_cost, 0.125, places=6)
        self.assertAlmostEqual(cb.cache_read_cost, 0.1125, places=6)
        self.assertAlmostEqual(cb.output_cost, 0.10, places=6)
        self.assertAlmostEqual(cb.total_cost, 0.3375, places=6)
        # Uncached: 1M input ($1.25) + 10k out ($0.10) = $1.35 -> savings = $1.0125
        self.assertAlmostEqual(cb.cache_savings, 1.0125, places=6)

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

            cfg = apply_plan_preset(QuotaConfig(), "pro")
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

            # 5H & Weekly token quotas (no monthly, no API-$ quota)
            q = data["quota"]
            self.assertNotIn("monthly", q)
            self.assertNotIn("daily", q)
            fh = q["five_hour"]
            wk = q["weekly"]
            self.assertTrue(fh["enabled"])
            self.assertEqual(fh["tokens_used"], 200_000)
            self.assertEqual(fh["tokens_remaining"], 24_800_000)
            self.assertGreater(fh["remaining_pct"], 98.0)
            self.assertEqual(wk["tokens_used"], 200_000)
            self.assertEqual(wk["tokens_limit"], 120_000_000)
            self.assertEqual(wk["tokens_remaining"], 119_800_000)

            # Free tier is weekly-only (no 5-hour window)
            free_cfg = apply_plan_preset(QuotaConfig(), "free")
            free_data = compute_dashboard_data(scan, free_cfg, range_key="5h", now=now)
            self.assertFalse(free_data["quota"]["five_hour"]["enabled"])
            self.assertEqual(free_data["quota"]["limiting_window"], "weekly")
            self.assertEqual(free_data["quota"]["weekly"]["tokens_limit"], 20_000_000)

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
            state = DashboardState(scanner, QuotaConfig(), load_custom_prices(None), config_path=root / "cfg.json")
            srv = create_server("127.0.0.1", 0, state, default_range="7d")
            port = srv.server_address[1]
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/data?range=7d", timeout=3) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(payload["summary"]["total_tokens"], 200_000)

                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/config",
                    data=json.dumps({"plan": "ultra", "apply_preset": True}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=3) as resp:
                    updated = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(updated["plan"], "ultra")
                self.assertEqual(updated["five_hour_token_limit"], 125_000_000)
                self.assertEqual(updated["weekly_token_limit"], 600_000_000)
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main()
