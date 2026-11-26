"""Zero-dependency local HTTP server for the Antigravity Usage live dashboard."""

from __future__ import annotations

import json
import threading
import urllib.parse
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .config import QuotaConfig, apply_plan_preset, save_config
from .dashboard import render_dashboard_html
from .metrics import VALID_RANGES, compute_dashboard_data
from .pricing import ModelSpec
from .scan import AntigravityScanner


class DashboardState:
    def __init__(
        self,
        scanner: AntigravityScanner,
        config: QuotaConfig,
        specs: dict[str, ModelSpec],
        hide_projects: bool = False,
        config_path: Path | None = None,
    ) -> None:
        self.scanner = scanner
        self.config = config
        self.specs = specs
        self.hide_projects = hide_projects
        self.config_path = config_path
        self.lock = threading.Lock()

    def get_payload(self, range_key: str) -> dict:
        with self.lock:
            scan = self.scanner.scan()
            return compute_dashboard_data(
                scan=scan,
                config=self.config,
                range_key=range_key,
                specs=self.specs,
                hide_projects=self.hide_projects,
            )

    def update_config(self, updates: dict) -> dict:
        with self.lock:
            cfg = self.config
            if "plan" in updates and isinstance(updates["plan"], str):
                plan_val = updates["plan"].lower().strip()
                if plan_val != "custom" and updates.get("apply_preset", True):
                    cfg = apply_plan_preset(cfg, plan_val)
                else:
                    cfg.plan = plan_val

            for field_name, cast in (
                ("five_hour_token_limit", int),
                ("five_hour_cost_limit", float),
                ("daily_cost_limit", float),
                ("monthly_cost_limit", float),
                ("context_warn_pct", float),
                ("context_critical_pct", float),
                ("refresh_seconds", int),
            ):
                if field_name in updates and updates[field_name] is not None:
                    try:
                        val = cast(updates[field_name])
                        if val > 0:
                            setattr(cfg, field_name, val)
                    except (TypeError, ValueError):
                        pass

            self.config = cfg
            try:
                save_config(cfg, self.config_path)
            except OSError:
                pass
            return asdict(cfg)


def create_server(
    host: str,
    port: int,
    state: DashboardState,
    default_range: str = "7d",
) -> ThreadingHTTPServer:
    html_bytes = render_dashboard_html(
        initial_data=None,
        default_range=default_range,
        live_mode=True,
    ).encode("utf-8")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return  # Keep terminal output clean

        def _send_bytes(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, status: int, payload: dict) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self._send_bytes(status, raw, "application/json; charset=utf-8")

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path

            if path in ("/", "/index.html"):
                self._send_bytes(HTTPStatus.OK, html_bytes, "text/html; charset=utf-8")
                return

            if path == "/api/health":
                self._send_json(HTTPStatus.OK, {"status": "ok"})
                return

            if path == "/api/config":
                with state.lock:
                    self._send_json(HTTPStatus.OK, asdict(state.config))
                return

            if path == "/api/data":
                qs = urllib.parse.parse_qs(parsed.query)
                rk = (qs.get("range") or [default_range])[0]
                if rk not in VALID_RANGES:
                    rk = default_range
                payload = state.get_payload(rk)
                self._send_json(HTTPStatus.OK, payload)
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/api/config":
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
                return

            try:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(min(length, 65_536))
                updates = json.loads(raw.decode("utf-8"))
                if not isinstance(updates, dict):
                    raise ValueError("Expected JSON object")
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            updated = state.update_config(updates)
            self._send_json(HTTPStatus.OK, updated)

    return ThreadingHTTPServer((host, port), Handler)
