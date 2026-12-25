"""Zero-dependency local HTTP server for the Antigravity Usage live dashboard."""

from __future__ import annotations

import ipaddress
import json
import math
import socket
import threading
import urllib.parse
from collections.abc import Iterable
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .config import DashboardConfig, save_config
from .dashboard import render_dashboard_html
from .metrics import VALID_RANGES, compute_dashboard_data
from .pricing import ModelSpec
from .scan import AntigravityScanner


class DashboardState:
    def __init__(
        self,
        scanner: AntigravityScanner,
        config: DashboardConfig,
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
            bounds = (
                ("context_warn_pct", float, 1.0, 99.0),
                ("context_critical_pct", float, 1.0, 100.0),
                ("refresh_seconds", int, 2, 300),
            )
            for field_name, cast, lo, hi in bounds:
                if field_name in updates and updates[field_name] is not None:
                    raw_val = updates[field_name]
                    if isinstance(raw_val, bool):
                        continue
                    try:
                        val = cast(raw_val)
                        if math.isfinite(val) and lo <= val <= hi:
                            setattr(cfg, field_name, val)
                    except (TypeError, ValueError):
                        pass

            if cfg.context_warn_pct >= cfg.context_critical_pct:
                cfg.context_warn_pct = max(1.0, cfg.context_critical_pct - 5.0)

            self.config = cfg
            try:
                save_config(cfg, self.config_path)
            except OSError:
                pass
            return asdict(cfg)


def host_name(value: str) -> str:
    """Return the lowercase name in a Host header or --allow-host value, without its port ("" if invalid)."""
    try:
        parsed = urllib.parse.urlsplit("//" + value.strip())
        parsed.port  # raises ValueError when the port is not a number
    except ValueError:
        return ""
    if parsed.path or parsed.query or parsed.fragment or "@" in parsed.netloc:
        return ""
    return (parsed.hostname or "").rstrip(".")


def _is_ip_address(name: str) -> bool:
    try:
        ipaddress.ip_address(name)
    except ValueError:
        return False
    return True


def create_server(
    host: str,
    port: int,
    state: DashboardState,
    default_range: str = "7d",
    allowed_hosts: Iterable[str] = (),
) -> ThreadingHTTPServer:
    # A website can point its own domain at 127.0.0.1 (DNS rebinding) and then read this server as
    # if it were its own. The browser still sends that domain as Host, so only known names get an
    # answer. IP addresses are safe to accept: they involve no DNS lookup to tamper with.
    machine = socket.gethostname()
    known_hosts = {host_name(h) for h in ("localhost", host, machine, f"{machine}.local", *allowed_hosts)} - {""}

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

        def _refuse_unknown_host(self) -> bool:
            """Send a 403 and return True if the request used a name this server does not know."""
            header = self.headers.get("Host")
            if header is None:  # Browsers always send it; some simple scripts do not.
                return False
            name = host_name(header)
            if name in known_hosts or _is_ip_address(name):
                return False
            text = (
                "This address is not on the dashboard's list of allowed names.\n"
                "If it is yours, restart antigravity-usage with --allow-host and the name in the address bar.\n"
            )
            self._send_bytes(HTTPStatus.FORBIDDEN, text.encode("utf-8"), "text/plain; charset=utf-8")
            return True

        def do_GET(self) -> None:  # noqa: N802
            if self._refuse_unknown_host():
                return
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

        def _is_allowed_origin(self) -> bool:
            origin = self.headers.get("Origin")
            if not origin:
                return True
            parsed_origin = urllib.parse.urlparse(origin)
            # The page's own address, which may be a LAN address or an --allow-host name.
            if parsed_origin.netloc.lower() == (self.headers.get("Host") or "").lower():
                return True
            return parsed_origin.hostname in ("127.0.0.1", "localhost", "::1", host)

        def do_POST(self) -> None:  # noqa: N802
            if self._refuse_unknown_host():
                return
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/api/config":
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
                return

            if not self._is_allowed_origin():
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Cross-origin POST not allowed"})
                return

            ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
            if ctype != "application/json":
                self._send_json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "Expected Content-Type: application/json"})
                return

            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 0 or length > 65_536:
                    raise ValueError("Invalid Content-Length")
                raw = self.rfile.read(length)
                updates = json.loads(raw.decode("utf-8"))
                if not isinstance(updates, dict):
                    raise ValueError("Expected JSON object")
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            updated = state.update_config(updates)
            self._send_json(HTTPStatus.OK, updated)

    return ThreadingHTTPServer((host, port), Handler)
