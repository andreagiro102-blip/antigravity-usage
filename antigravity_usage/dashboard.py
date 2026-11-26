"""Self-contained interactive HTML/CSS/JS/SVG dashboard for Antigravity Usage."""

from __future__ import annotations

import json

from . import __version__


def render_dashboard_html(
    initial_data: dict | None = None,
    default_range: str = "7d",
    live_mode: bool = True,
) -> str:
    """Render the complete zero-dependency dashboard HTML.

    When `live_mode=True`, the page fetches `/api/data?range=...` every 5 seconds.
    When `live_mode=False`, `initial_data` is a mapping `{range_key: payload}` embedded
    directly in the page so all range tabs and charts work 100% offline.
    """
    embedded_json = "null"
    if initial_data is not None:
        embedded_json = json.dumps(initial_data, ensure_ascii=False).replace("</", "<\\/")

    html = _HTML_TEMPLATE
    html = html.replace("__VERSION__", __version__)
    html = html.replace("__DEFAULT_RANGE__", default_range)
    html = html.replace("__LIVE_MODE__", "true" if live_mode else "false")
    html = html.replace("__EMBEDDED_DATA__", embedded_json)
    return html


_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Antigravity Usage — Context, Quota &amp; API Cost Dashboard</title>
<style>
:root {
  --bg: #090c12;
  --bg-elev: #0f141e;
  --card: #121824;
  --card-hover: #171f2f;
  --border: rgba(255, 255, 255, 0.08);
  --border-strong: rgba(255, 255, 255, 0.14);
  --text: #eef2f8;
  --text-2: #9aa7bd;
  --text-3: #64748b;
  --indigo: #6366f1;
  --indigo-soft: rgba(99, 102, 241, 0.16);
  --cyan: #22d3ee;
  --cyan-soft: rgba(34, 211, 238, 0.15);
  --amber: #f59e0b;
  --amber-soft: rgba(245, 158, 11, 0.16);
  --emerald: #10b981;
  --emerald-soft: rgba(16, 185, 129, 0.16);
  --rose: #f43f5e;
  --rose-soft: rgba(244, 63, 94, 0.16);
  --shadow: 0 12px 32px rgba(0, 0, 0, 0.36);
  --radius: 14px;
  --font-sans: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  --font-mono: "JetBrains Mono", "Cascadia Code", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}

html[data-theme="light"] {
  --bg: #f4f6fb;
  --bg-elev: #ffffff;
  --card: #ffffff;
  --card-hover: #f8fafc;
  --border: rgba(15, 23, 42, 0.09);
  --border-strong: rgba(15, 23, 42, 0.16);
  --text: #0f172a;
  --text-2: #475569;
  --text-3: #64748b;
  --indigo: #4f46e5;
  --indigo-soft: rgba(79, 70, 229, 0.11);
  --cyan: #0891b2;
  --cyan-soft: rgba(8, 145, 178, 0.11);
  --amber: #d97706;
  --amber-soft: rgba(217, 119, 6, 0.12);
  --emerald: #059669;
  --emerald-soft: rgba(5, 150, 105, 0.12);
  --rose: #e11d48;
  --rose-soft: rgba(225, 29, 72, 0.12);
  --shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
}

* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: var(--font-sans);
  background: var(--bg);
  color: var(--text);
  line-height: 1.45;
  -webkit-font-smoothing: antialiased;
  min-height: 100vh;
}
.mono { font-family: var(--font-mono); font-variant-numeric: tabular-nums; }
.num { font-variant-numeric: tabular-nums; }

/* Top Bar */
.topbar {
  position: sticky;
  top: 0;
  z-index: 40;
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  background: color-mix(in srgb, var(--bg) 82%, transparent);
  border-bottom: 1px solid var(--border);
}
.topbar-inner {
  max-width: 1380px;
  margin: 0 auto;
  padding: 12px 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.brand {
  display: flex;
  align-items: center;
  gap: 11px;
}
.brand-icon {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: linear-gradient(135deg, #6366f1 0%, #22d3ee 100%);
  display: grid;
  place-items: center;
  box-shadow: 0 4px 16px rgba(99, 102, 241, 0.35);
}
.brand-title { font-size: 16px; font-weight: 700; letter-spacing: -0.02em; }
.brand-sub { font-size: 11.5px; color: var(--text-3); display: flex; align-items: center; gap: 8px; }

.live-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.03em;
  background: var(--emerald-soft);
  color: var(--emerald);
  border: 1px solid color-mix(in srgb, var(--emerald) 30%, transparent);
  cursor: pointer;
  user-select: none;
}
.live-pill.paused {
  background: var(--amber-soft);
  color: var(--amber);
  border-color: color-mix(in srgb, var(--amber) 30%, transparent);
}
.live-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: currentColor;
  animation: pulse 1.8s infinite;
}
.live-pill.paused .live-dot { animation: none; opacity: 0.65; }
@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.35; transform: scale(0.8); }
}

.segmented {
  display: inline-flex;
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 3px;
  gap: 2px;
}
.seg-btn {
  border: none;
  background: transparent;
  color: var(--text-2);
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 600;
  padding: 6px 12px;
  border-radius: 7px;
  cursor: pointer;
  transition: all 0.15s ease;
}
.seg-btn:hover { color: var(--text); }
.seg-btn.active {
  background: var(--indigo);
  color: #fff;
  box-shadow: 0 2px 10px rgba(99, 102, 241, 0.35);
}

.actions {
  display: flex;
  align-items: center;
  gap: 8px;
}
.btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 7px 12px;
  border-radius: 9px;
  border: 1px solid var(--border);
  background: var(--card);
  color: var(--text);
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}
.btn:hover { background: var(--card-hover); border-color: var(--border-strong); }
.btn-primary {
  background: var(--indigo);
  border-color: var(--indigo);
  color: #fff;
}
.btn-primary:hover { background: #5558e6; border-color: #5558e6; }

/* Main Container */
.container {
  max-width: 1380px;
  margin: 0 auto;
  padding: 22px 24px 56px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

/* Grid Systems */
.hero-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}
.mid-grid {
  display: grid;
  grid-template-columns: minmax(0, 5fr) minmax(0, 7fr);
  gap: 16px;
}
.two-col {
  display: grid;
  grid-template-columns: minmax(0, 5fr) minmax(0, 7fr);
  gap: 16px;
}

@media (max-width: 1120px) {
  .hero-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .mid-grid, .two-col { grid-template-columns: 1fr; }
}
@media (max-width: 640px) {
  .hero-grid { grid-template-columns: 1fr; }
  .topbar-inner { padding: 10px 14px; }
  .container { padding: 14px; }
}

/* Cards */
.card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 18px 20px;
  box-shadow: var(--shadow);
  position: relative;
}
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}
.card-title {
  font-size: 13.5px;
  font-weight: 600;
  letter-spacing: -0.01em;
  display: flex;
  align-items: center;
  gap: 8px;
}
.card-kicker {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--text-3);
  font-weight: 600;
}

/* Hero KPI Cards */
.kpi-card {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 162px;
}
.kpi-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.kpi-val {
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -0.03em;
  line-height: 1.1;
  margin-top: 6px;
}
.kpi-sub {
  font-size: 12px;
  color: var(--text-2);
  margin-top: 5px;
}
.badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
}
.badge-emerald { background: var(--emerald-soft); color: var(--emerald); }
.badge-amber { background: var(--amber-soft); color: var(--amber); }
.badge-rose { background: var(--rose-soft); color: var(--rose); }
.badge-indigo { background: var(--indigo-soft); color: var(--indigo); }
.badge-cyan { background: var(--cyan-soft); color: var(--cyan); }

/* Progress Bars */
.bar-track {
  width: 100%;
  height: 8px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--text) 9%, transparent);
  overflow: hidden;
  display: flex;
}
.bar-track.lg { height: 10px; }
.bar-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 0.35s ease;
}
.bar-seg { height: 100%; transition: width 0.35s ease; }

/* Ring Gauge */
.ring-wrap {
  position: relative;
  width: 68px;
  height: 68px;
  flex-shrink: 0;
}
.ring-label {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  font-family: var(--font-mono);
  font-size: 13px;
  font-weight: 700;
}

/* Select dropdown */
.select {
  background: var(--bg-elev);
  color: var(--text);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  padding: 6px 10px;
  font-size: 12.5px;
  font-family: var(--font-sans);
  max-width: 380px;
  cursor: pointer;
}
.select:focus { outline: 2px solid var(--indigo); outline-offset: 1px; }

/* Context Inspector Stats Strip */
.stat-strip {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 10px;
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
}
@media (max-width: 900px) { .stat-strip { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
.mini-stat-label { font-size: 11px; color: var(--text-3); }
.mini-stat-val { font-size: 14.5px; font-weight: 600; margin-top: 2px; }

/* Quota Meter Block */
.quota-item {
  padding: 13px 14px;
  border-radius: 11px;
  background: color-mix(in srgb, var(--bg) 55%, var(--card));
  border: 1px solid var(--border);
  margin-bottom: 11px;
}
.quota-item:last-of-type { margin-bottom: 0; }
.quota-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 7px;
  gap: 8px;
}
.quota-name { font-size: 13px; font-weight: 600; }
.quota-pct { font-size: 13px; font-weight: 700; }
.quota-meta {
  display: flex;
  justify-content: space-between;
  font-size: 11.5px;
  color: var(--text-2);
  margin-top: 7px;
  flex-wrap: wrap;
  gap: 6px;
}

/* Token Type Donut + Table */
.type-layout {
  display: grid;
  grid-template-columns: 185px minmax(0, 1fr);
  gap: 18px;
  align-items: center;
}
@media (max-width: 720px) { .type-layout { grid-template-columns: 1fr; justify-items: center; } }

.swatch {
  display: inline-block;
  width: 9px;
  height: 9px;
  border-radius: 3px;
  margin-right: 7px;
  flex-shrink: 0;
}

/* Tables */
.table-wrap { width: 100%; overflow-x: auto; }
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.5px;
}
th {
  text-align: left;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--text-3);
  padding: 8px 10px;
  border-bottom: 1px solid var(--border);
  white-space: nowrap;
}
td {
  padding: 9px 10px;
  border-bottom: 1px solid var(--border);
  white-space: nowrap;
}
tr:last-child td { border-bottom: none; }
.right { text-align: right; }
.clickable-row { cursor: pointer; transition: background 0.12s; }
.clickable-row:hover { background: var(--card-hover); }
.clickable-row.selected { background: var(--indigo-soft); }

/* Model Stacked Bars */
.model-bars {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 16px;
}
.model-bar-row {
  display: grid;
  grid-template-columns: 180px minmax(0, 1fr) 92px;
  align-items: center;
  gap: 12px;
  font-size: 12.5px;
}
@media (max-width: 640px) { .model-bar-row { grid-template-columns: 120px minmax(0, 1fr) 74px; } }
.model-bar-name {
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.legend-row {
  display: flex;
  align-items: center;
  gap: 16px;
  font-size: 11.5px;
  color: var(--text-2);
  flex-wrap: wrap;
}
.legend-item { display: inline-flex; align-items: center; }

/* Chart Wrapper + Floating Tooltip */
.chart-box { position: relative; width: 100%; }
.chart-svg { width: 100%; display: block; overflow: visible; }
.tooltip {
  position: fixed;
  pointer-events: none;
  z-index: 100;
  background: var(--bg-elev);
  border: 1px solid var(--border-strong);
  border-radius: 10px;
  padding: 10px 12px;
  font-size: 12px;
  color: var(--text);
  box-shadow: 0 14px 36px rgba(0, 0, 0, 0.45);
  min-width: 190px;
  opacity: 0;
  transition: opacity 0.1s ease;
}
.tooltip.show { opacity: 1; }
.tt-title { font-weight: 700; margin-bottom: 5px; font-size: 12px; }
.tt-row { display: flex; justify-content: space-between; gap: 14px; margin-top: 2px; color: var(--text-2); }
.tt-row strong { color: var(--text); font-family: var(--font-mono); }

/* Insight Strip */
.insight-strip {
  margin-top: 14px;
  padding: 10px 13px;
  border-radius: 10px;
  background: var(--cyan-soft);
  border: 1px solid color-mix(in srgb, var(--cyan) 28%, transparent);
  font-size: 12px;
  color: var(--text);
  display: flex;
  align-items: center;
  gap: 9px;
}

/* Modal */
.modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 80;
  background: rgba(5, 8, 15, 0.72);
  backdrop-filter: blur(6px);
  display: none;
  place-items: center;
  padding: 20px;
}
.modal-backdrop.open { display: grid; }
.modal {
  width: 100%;
  max-width: 520px;
  background: var(--card);
  border: 1px solid var(--border-strong);
  border-radius: 16px;
  padding: 22px;
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.55);
}
.preset-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
  margin: 12px 0 16px;
}
.preset-btn {
  padding: 9px 8px;
  border-radius: 9px;
  border: 1px solid var(--border);
  background: var(--bg-elev);
  color: var(--text);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  text-align: center;
}
.preset-btn.active {
  border-color: var(--indigo);
  background: var(--indigo-soft);
  color: var(--text);
}
.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.field label {
  display: block;
  font-size: 11.5px;
  color: var(--text-2);
  margin-bottom: 5px;
}
.field input {
  width: 100%;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid var(--border-strong);
  background: var(--bg-elev);
  color: var(--text);
  font-family: var(--font-mono);
  font-size: 13px;
}
.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 18px;
}

/* Footer */
.footer {
  text-align: center;
  font-size: 11.5px;
  color: var(--text-3);
  margin-top: 10px;
}
.truncate {
  max-width: 210px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  display: inline-block;
  vertical-align: bottom;
}
.status-dot {
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  margin-right: 6px;
}
.empty-state {
  padding: 28px;
  text-align: center;
  color: var(--text-3);
  font-size: 13px;
}
</style>
</head>
<body>

<header class="topbar">
  <div class="topbar-inner">
    <div class="brand">
      <div class="brand-icon" aria-hidden="true">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 2L2 7l10 5 10-5-10-5z"/>
          <path d="M2 17l10 5 10-5"/>
          <path d="M2 12l10 5 10-5"/>
        </svg>
      </div>
      <div>
        <div class="brand-title">Antigravity Usage</div>
        <div class="brand-sub">
          <span id="livePill" class="live-pill" title="Click to pause or resume auto-refresh">
            <span class="live-dot"></span><span id="liveText">LIVE · 5s</span>
          </span>
          <span id="lastUpdated" class="mono">Loading...</span>
        </div>
      </div>
    </div>

    <div class="segmented" id="rangeBar" role="tablist" aria-label="Time Range">
      <button class="seg-btn" data-range="5h">5H</button>
      <button class="seg-btn" data-range="24h">24H</button>
      <button class="seg-btn" data-range="7d">7D</button>
      <button class="seg-btn" data-range="30d">30D</button>
      <button class="seg-btn" data-range="all">ALL</button>
    </div>

    <div class="actions">
      <button class="btn" id="openQuotaBtn">⚙ Quota &amp; Plan</button>
      <button class="btn" id="exportJsonBtn">↓ JSON</button>
      <button class="btn" id="themeBtn" title="Toggle Dark / Light theme">☀ Light</button>
      <button class="btn" id="refreshBtn" title="Refresh now">↻</button>
    </div>
  </div>
</header>

<main class="container">
  <!-- HERO 4 KPI CARDS -->
  <section class="hero-grid">
    <!-- 1. Active Context Window -->
    <div class="card kpi-card">
      <div class="kpi-top">
        <div>
          <div class="card-kicker">Active Context Window</div>
          <div class="kpi-val mono" id="heroCtxVal">—</div>
          <div class="kpi-sub" id="heroCtxSub">No active session</div>
        </div>
        <div class="ring-wrap">
          <svg width="68" height="68" viewBox="0 0 68 68">
            <circle cx="34" cy="34" r="28" fill="none" stroke="rgba(148,163,184,0.18)" stroke-width="6"/>
            <circle id="heroCtxRing" cx="34" cy="34" r="28" fill="none" stroke="#10b981" stroke-width="6"
              stroke-linecap="round" stroke-dasharray="175.93" stroke-dashoffset="175.93"
              transform="rotate(-90 34 34)" style="transition:stroke-dashoffset 0.4s ease,stroke 0.3s ease"/>
          </svg>
          <div class="ring-label" id="heroCtxPct">0%</div>
        </div>
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-top:12px;gap:8px;flex-wrap:wrap;">
        <span class="badge badge-indigo" id="heroCtxModel">—</span>
        <span class="mono" style="font-size:11.5px;color:var(--text-2)" id="heroCtxHeadroom">—</span>
      </div>
    </div>

    <!-- 2. Remaining Usage -->
    <div class="card kpi-card">
      <div>
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <div class="card-kicker" id="heroQuotaKicker">Remaining Usage (5H)</div>
          <span class="badge badge-cyan" id="heroPlanBadge">Pro</span>
        </div>
        <div class="kpi-val mono" id="heroQuotaPct">—</div>
        <div class="kpi-sub" id="heroQuotaSub">—</div>
      </div>
      <div style="margin-top:12px;">
        <div class="bar-track lg">
          <div id="heroQuotaBar" class="bar-fill" style="width:100%;background:linear-gradient(90deg,#10b981,#22d3ee)"></div>
        </div>
        <div style="display:flex;justify-content:space-between;font-size:11.5px;color:var(--text-2);margin-top:7px;">
          <span id="heroQuotaReset" class="mono">Resets in —</span>
          <span id="heroBurnRate" class="mono">0 tok/min</span>
        </div>
      </div>
    </div>

    <!-- 3. API-Equivalent Cost -->
    <div class="card kpi-card">
      <div>
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <div class="card-kicker">API-Equivalent Cost</div>
          <span class="badge badge-emerald" id="heroCacheSaved">Saved $0.00</span>
        </div>
        <div class="kpi-val mono" id="heroCostVal">$0.00</div>
        <div class="kpi-sub" id="heroCostSub">—</div>
      </div>
      <div class="mono" style="display:flex;justify-content:space-between;font-size:11.5px;color:var(--text-2);margin-top:12px;padding-top:9px;border-top:1px solid var(--border);" id="heroCostSplit">
        <span>In $0</span><span>Cache $0</span><span>Out $0</span>
      </div>
    </div>

    <!-- 4. Total Tokens -->
    <div class="card kpi-card">
      <div>
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <div class="card-kicker">Total Tokens</div>
          <span class="badge badge-amber" id="heroCacheHit">0% cache hit</span>
        </div>
        <div class="kpi-val mono" id="heroTokVal">0</div>
        <div class="kpi-sub" id="heroTokSub">—</div>
      </div>
      <div style="margin-top:12px;">
        <div class="bar-track lg" id="heroTokBar">
          <div class="bar-seg" style="width:0%;background:#22d3ee" title="Cache Read"></div>
          <div class="bar-seg" style="width:0%;background:#6366f1" title="Input"></div>
          <div class="bar-seg" style="width:0%;background:#f59e0b" title="Output"></div>
        </div>
        <div class="legend-row" style="margin-top:7px;gap:12px;font-size:11px;">
          <span class="legend-item"><span class="swatch" style="background:#22d3ee"></span>Cache</span>
          <span class="legend-item"><span class="swatch" style="background:#6366f1"></span>Input</span>
          <span class="legend-item"><span class="swatch" style="background:#f59e0b"></span>Output</span>
        </div>
      </div>
    </div>
  </section>

  <!-- CONTEXT WINDOW INSPECTOR -->
  <section class="card" id="contextSection">
    <div class="card-header">
      <div>
        <div class="card-kicker">Context Window Inspector</div>
        <div class="card-title" style="margin-top:2px;">Live Prompt Context Growth &amp; Compaction Timeline</div>
      </div>
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
        <select id="convSelect" class="select" aria-label="Select conversation"></select>
        <div class="segmented" id="ctxScaleBar">
          <button class="seg-btn active" data-scale="auto">Auto Zoom</button>
          <button class="seg-btn" data-scale="full">Full Window</button>
        </div>
      </div>
    </div>
    <div class="chart-box" id="ctxChartBox"></div>
    <div class="stat-strip" id="ctxStatStrip"></div>
  </section>

  <!-- QUOTA RUNWAY + TOKEN BREAKDOWN BY TYPE -->
  <section class="mid-grid">
    <!-- Left: Remaining Quota & Runway -->
    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-kicker">Remaining Usage &amp; Runway</div>
          <div class="card-title" style="margin-top:2px;">5-Hour &amp; Weekly Token Quotas</div>
        </div>
        <button class="btn" id="inlineQuotaBtn" style="padding:5px 10px;font-size:11.5px;">Edit Limits</button>
      </div>
      <div id="quotaMeters"></div>
      <div style="font-size:11px;color:var(--text-3);margin-top:12px;line-height:1.45;">
        Antigravity quotas are token-based across a <strong>5-hour rolling window</strong> and a <strong>7-day weekly cap</strong> (Free refreshes weekly only). API-equivalent cost is tracked separately for cost analysis.
      </div>
    </div>

    <!-- Right: Token Breakdown by Type -->
    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-kicker">Token Breakdown by Type</div>
          <div class="card-title" style="margin-top:2px;">Cache Read vs Input (Uncached) vs Output</div>
        </div>
        <div class="segmented" id="typeModeBar">
          <button class="seg-btn active" data-mode="tokens">By Tokens</button>
          <button class="seg-btn" data-mode="cost">By Cost ($)</button>
        </div>
      </div>
      <div class="type-layout">
        <div id="typeDonutBox" style="width:185px;height:185px;position:relative;"></div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Type</th>
                <th class="right">Tokens</th>
                <th class="right">Tok %</th>
                <th class="right">API Cost</th>
                <th class="right">Cost %</th>
                <th class="right">$/1M</th>
              </tr>
            </thead>
            <tbody id="typeTableBody"></tbody>
          </table>
        </div>
      </div>
      <div class="insight-strip" id="typeInsight"></div>
    </div>
  </section>

  <!-- MODEL BREAKDOWN -->
  <section class="card">
    <div class="card-header">
      <div>
        <div class="card-kicker">Model Breakdown</div>
        <div class="card-title" style="margin-top:2px;">Tokens by Type, Cache Efficiency &amp; API Cost per Model</div>
      </div>
      <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
        <div class="legend-row">
          <span class="legend-item"><span class="swatch" style="background:#22d3ee"></span>Cache Read</span>
          <span class="legend-item"><span class="swatch" style="background:#6366f1"></span>Input</span>
          <span class="legend-item"><span class="swatch" style="background:#f59e0b"></span>Output</span>
        </div>
        <div class="segmented" id="modelModeBar">
          <button class="seg-btn active" data-mode="cost">By Cost ($)</button>
          <button class="seg-btn" data-mode="tokens">By Tokens</button>
        </div>
      </div>
    </div>
    <div class="model-bars" id="modelBars"></div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Model</th>
            <th class="right">Context</th>
            <th class="right">Steps</th>
            <th class="right">Input</th>
            <th class="right">Cache Read</th>
            <th class="right">Output</th>
            <th class="right">Cache Hit</th>
            <th class="right">API Cost</th>
            <th class="right">Share</th>
          </tr>
        </thead>
        <tbody id="modelTableBody"></tbody>
      </table>
    </div>
  </section>

  <!-- USAGE TIMELINE -->
  <section class="card">
    <div class="card-header">
      <div>
        <div class="card-kicker">Usage Over Time</div>
        <div class="card-title" style="margin-top:2px;" id="timelineTitle">Daily Token &amp; API-Equivalent Cost Trend</div>
      </div>
      <div class="segmented" id="timelineModeBar">
        <button class="seg-btn active" data-mode="tokens">Tokens by Type</button>
        <button class="seg-btn" data-mode="cost">API Cost ($)</button>
      </div>
    </div>
    <div class="chart-box" id="timelineChartBox"></div>
  </section>

  <!-- WORKSPACES + RECENT CONVERSATIONS -->
  <section class="two-col">
    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-kicker">Workspaces</div>
          <div class="card-title" style="margin-top:2px;">Spend &amp; Volume by Project</div>
        </div>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Workspace</th>
              <th class="right">Sessions</th>
              <th class="right">Tokens</th>
              <th class="right">Cache Hit</th>
              <th class="right">API Cost</th>
            </tr>
          </thead>
          <tbody id="wsTableBody"></tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-kicker">Recent Conversations</div>
          <div class="card-title" style="margin-top:2px;">Click a Session to Inspect Its Context Window</div>
        </div>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Session</th>
              <th>Model</th>
              <th class="right">Context Fill</th>
              <th class="right">Compacts</th>
              <th class="right">Cost</th>
            </tr>
          </thead>
          <tbody id="convTableBody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <footer class="footer">
    Antigravity Usage v__VERSION__ · 100% local telemetry from <code>~/.gemini/antigravity/brain</code> · Zero cloud uploads · API-equivalent pricing is an estimate based on list rates.
  </footer>
</main>

<!-- FLOATING TOOLTIP -->
<div id="tooltip" class="tooltip"></div>

<!-- QUOTA SETTINGS MODAL -->
<div id="quotaModal" class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="quotaModalTitle">
  <div class="modal">
    <div class="card-header" style="margin-bottom:6px;">
      <div class="card-title" id="quotaModalTitle">Quota &amp; Plan Settings</div>
      <button class="btn" id="closeModalBtn" style="padding:4px 9px;">✕</button>
    </div>
    <p style="font-size:12px;color:var(--text-2);">Choose an Antigravity tier or set custom 5-hour and weekly token limits (set 5-Hour to <code>0</code> for weekly-only plans).</p>
    <div class="preset-grid" id="presetGrid">
      <button class="preset-btn" data-plan="free">Free</button>
      <button class="preset-btn" data-plan="pro">Pro</button>
      <button class="preset-btn" data-plan="ultra">Ultra</button>
      <button class="preset-btn" data-plan="custom">Custom</button>
    </div>
    <div class="form-grid">
      <div class="field">
        <label for="inp5hTok">5-Hour Token Limit (0 = off)</label>
        <input id="inp5hTok" type="number" min="0" step="1000000">
      </div>
      <div class="field">
        <label for="inpWeeklyTok">Weekly Token Limit (7D)</label>
        <input id="inpWeeklyTok" type="number" min="1000000" step="5000000">
      </div>
      <div class="field">
        <label for="inpWarn">Context Warn (%)</label>
        <input id="inpWarn" type="number" min="10" max="95" step="5">
      </div>
      <div class="field">
        <label for="inpCrit">Context Critical (%)</label>
        <input id="inpCrit" type="number" min="20" max="99" step="5">
      </div>
    </div>
    <div class="modal-footer">
      <button class="btn" id="cancelModalBtn">Cancel</button>
      <button class="btn btn-primary" id="saveQuotaBtn">Save Limits</button>
    </div>
  </div>
</div>

<script>
(() => {
  const LIVE_MODE = __LIVE_MODE__;
  const EMBEDDED_DATA = __EMBEDDED_DATA__;
  let currentRange = "__DEFAULT_RANGE__";
  let currentData = null;
  let selectedConvId = null;
  let ctxScale = "auto";
  let typeMode = "tokens";
  let modelMode = "cost";
  let timelineMode = "tokens";
  let autoRefresh = LIVE_MODE;
  let refreshTimer = null;

  const $ = (id) => document.getElementById(id);
  const tooltip = $("tooltip");

  function fmtTokens(n) {
    n = Number(n || 0);
    if (n >= 1e9) return (n / 1e9).toFixed(2) + "B";
    if (n >= 1e6) return (n / 1e6).toFixed(2) + "M";
    if (n >= 1e3) return (n / 1e3).toFixed(1) + "K";
    return String(Math.round(n));
  }
  function fmtUsd(v) {
    v = Number(v || 0);
    if (v >= 1000) return "$" + v.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 0 });
    if (v >= 100) return "$" + v.toFixed(1);
    return "$" + v.toFixed(2);
  }
  function fmtDur(sec) {
    sec = Math.max(0, Math.floor(Number(sec || 0)));
    if (sec === 0) return "ready";
    const d = Math.floor(sec / 86400);
    const h = Math.floor((sec % 86400) / 3600);
    const m = Math.floor((sec % 3600) / 60);
    if (d > 0) return `${d}d ${h}h`;
    if (h > 0) return `${h}h ${String(m).padStart(2, "0")}m`;
    return `${m}m`;
  }
  function fmtRelTime(iso) {
    if (!iso) return "";
    const diff = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
    if (diff < 60) return "just now";
    if (diff < 3600) return Math.floor(diff / 60) + "m ago";
    if (diff < 86400) return Math.floor(diff / 3600) + "h ago";
    return Math.floor(diff / 86400) + "d ago";
  }
  function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function meterColor(usedPct, warn = 70, crit = 85) {
    if (usedPct >= crit) return "var(--rose)";
    if (usedPct >= warn) return "var(--amber)";
    return "var(--emerald)";
  }
  function showTip(evt, html) {
    tooltip.innerHTML = html;
    tooltip.classList.add("show");
    const pad = 14;
    const w = tooltip.offsetWidth || 210;
    const h = tooltip.offsetHeight || 100;
    let x = evt.clientX + pad;
    let y = evt.clientY + pad;
    if (x + w > window.innerWidth - 10) x = evt.clientX - w - pad;
    if (y + h > window.innerHeight - 10) y = evt.clientY - h - pad;
    tooltip.style.left = Math.max(8, x) + "px";
    tooltip.style.top = Math.max(8, y) + "px";
  }
  function hideTip() { tooltip.classList.remove("show"); }

  // Theme toggle
  const savedTheme = localStorage.getItem("ag_usage_theme");
  if (savedTheme === "light" || savedTheme === "dark") {
    document.documentElement.setAttribute("data-theme", savedTheme);
  }
  function syncThemeBtn() {
    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    $("themeBtn").textContent = isLight ? "☾ Dark" : "☀ Light";
  }
  syncThemeBtn();
  $("themeBtn").addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("ag_usage_theme", next);
    syncThemeBtn();
  });

  // Live pill
  function syncLivePill() {
    const pill = $("livePill");
    if (!LIVE_MODE) {
      pill.classList.add("paused");
      $("liveText").textContent = "SNAPSHOT";
      return;
    }
    pill.classList.toggle("paused", !autoRefresh);
    const sec = currentData?.config?.refresh_seconds || 5;
    $("liveText").textContent = autoRefresh ? `LIVE · ${sec}s` : "PAUSED";
  }
  $("livePill").addEventListener("click", () => {
    if (!LIVE_MODE) return;
    autoRefresh = !autoRefresh;
    syncLivePill();
    scheduleRefresh();
  });

  // Range buttons
  function syncRangeButtons() {
    document.querySelectorAll("#rangeBar .seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.range === currentRange);
    });
  }
  $("rangeBar").addEventListener("click", (e) => {
    const btn = e.target.closest(".seg-btn");
    if (!btn) return;
    currentRange = btn.dataset.range;
    syncRangeButtons();
    loadData();
  });

  $("ctxScaleBar").addEventListener("click", (e) => {
    const btn = e.target.closest(".seg-btn");
    if (!btn) return;
    ctxScale = btn.dataset.scale;
    document.querySelectorAll("#ctxScaleBar .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
    if (currentData) renderContextInspector(currentData);
  });
  $("typeModeBar").addEventListener("click", (e) => {
    const btn = e.target.closest(".seg-btn");
    if (!btn) return;
    typeMode = btn.dataset.mode;
    document.querySelectorAll("#typeModeBar .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
    if (currentData) renderTokenTypes(currentData);
  });
  $("modelModeBar").addEventListener("click", (e) => {
    const btn = e.target.closest(".seg-btn");
    if (!btn) return;
    modelMode = btn.dataset.mode;
    document.querySelectorAll("#modelModeBar .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
    if (currentData) renderModels(currentData);
  });
  $("timelineModeBar").addEventListener("click", (e) => {
    const btn = e.target.closest(".seg-btn");
    if (!btn) return;
    timelineMode = btn.dataset.mode;
    document.querySelectorAll("#timelineModeBar .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
    if (currentData) renderTimeline(currentData);
  });

  $("convSelect").addEventListener("change", (e) => {
    selectedConvId = e.target.value;
    if (currentData) {
      renderContextInspector(currentData);
      renderConversationsTable(currentData);
    }
  });
  $("refreshBtn").addEventListener("click", () => loadData());
  $("exportJsonBtn").addEventListener("click", () => {
    if (!currentData) return;
    const blob = new Blob([JSON.stringify(currentData, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `antigravity-usage-${currentRange}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  });

  // Modal
  let modalPlan = "pro";
  function openModal() {
    if (!currentData) return;
    const cfg = currentData.config;
    modalPlan = cfg.plan || "pro";
    syncPresetButtons();
    $("inp5hTok").value = cfg.five_hour_token_limit;
    $("inpWeeklyTok").value = cfg.weekly_token_limit;
    $("inpWarn").value = cfg.context_warn_pct;
    $("inpCrit").value = cfg.context_critical_pct;
    $("quotaModal").classList.add("open");
  }
  function closeModal() { $("quotaModal").classList.remove("open"); }
  function syncPresetButtons() {
    document.querySelectorAll("#presetGrid .preset-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.plan === modalPlan);
    });
  }
  $("openQuotaBtn").addEventListener("click", openModal);
  $("inlineQuotaBtn").addEventListener("click", openModal);
  $("closeModalBtn").addEventListener("click", closeModal);
  $("cancelModalBtn").addEventListener("click", closeModal);
  $("quotaModal").addEventListener("click", (e) => { if (e.target === $("quotaModal")) closeModal(); });
  $("presetGrid").addEventListener("click", (e) => {
    const btn = e.target.closest(".preset-btn");
    if (!btn || !currentData) return;
    modalPlan = btn.dataset.plan;
    syncPresetButtons();
    const preset = currentData.plan_presets?.[modalPlan];
    if (preset && modalPlan !== "custom") {
      $("inp5hTok").value = preset.five_hour_token_limit;
      $("inpWeeklyTok").value = preset.weekly_token_limit;
    }
  });
  ["inp5hTok", "inpWeeklyTok"].forEach((id) => {
    $(id).addEventListener("input", () => { modalPlan = "custom"; syncPresetButtons(); });
  });
  $("saveQuotaBtn").addEventListener("click", async () => {
    const payload = {
      plan: modalPlan,
      apply_preset: false,
      five_hour_token_limit: Math.max(0, Number($("inp5hTok").value) || 0),
      weekly_token_limit: Math.max(1, Number($("inpWeeklyTok").value) || 120000000),
      context_warn_pct: Number($("inpWarn").value),
      context_critical_pct: Number($("inpCrit").value),
    };
    if (LIVE_MODE) {
      await fetch("/api/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      closeModal();
      loadData();
    } else if (EMBEDDED_DATA) {
      // Update offline snapshot in-memory
      Object.values(EMBEDDED_DATA).forEach((d) => {
        Object.assign(d.config, payload);
        d.quota.plan = payload.plan;
        d.quota.plan_label = d.plan_presets?.[payload.plan]?.label || "Custom Quota";
        const fh = d.quota.five_hour;
        fh.tokens_limit = payload.five_hour_token_limit;
        fh.enabled = fh.tokens_limit > 0;
        if (fh.enabled) {
          fh.tokens_remaining = Math.max(0, fh.tokens_limit - fh.tokens_used);
          fh.used_pct = Math.min(100, (fh.tokens_used / fh.tokens_limit) * 100);
          fh.remaining_pct = Math.max(0, 100 - fh.used_pct);
        } else {
          fh.tokens_remaining = 0;
          fh.used_pct = 0;
          fh.remaining_pct = 0;
        }
        const wk = d.quota.weekly;
        wk.tokens_limit = payload.weekly_token_limit;
        wk.tokens_remaining = Math.max(0, wk.tokens_limit - wk.tokens_used);
        wk.used_pct = Math.min(100, (wk.tokens_used / wk.tokens_limit) * 100);
        wk.remaining_pct = Math.max(0, 100 - wk.used_pct);
        if (!fh.enabled || wk.remaining_pct < fh.remaining_pct) {
          d.quota.effective_remaining_pct = wk.remaining_pct;
          d.quota.limiting_window = "weekly";
        } else {
          d.quota.effective_remaining_pct = fh.remaining_pct;
          d.quota.limiting_window = "five_hour";
        }
      });
      closeModal();
      renderAll(EMBEDDED_DATA[currentRange]);
    }
  });

  // Renderers
  function renderHero(data) {
    const ctx = data.active_context;
    const cfg = data.config;
    const ring = $("heroCtxRing");
    const circ = 2 * Math.PI * 28;
    if (ctx) {
      $("heroCtxVal").innerHTML = `${esc(fmtTokens(ctx.current_context))}<span style="font-size:15px;font-weight:500;color:var(--text-3)"> / ${esc(fmtTokens(ctx.context_limit))}</span>`;
      $("heroCtxSub").textContent = `${ctx.title.slice(0, 32)}${ctx.title.length > 32 ? "…" : ""} · ${ctx.compactions} compact${ctx.compactions === 1 ? "" : "s"}`;
      $("heroCtxPct").textContent = `${ctx.current_pct.toFixed(1)}%`;
      ring.style.strokeDashoffset = String(circ * (1 - Math.min(100, ctx.current_pct) / 100));
      ring.style.stroke = meterColor(ctx.current_pct, cfg.context_warn_pct, cfg.context_critical_pct);
      $("heroCtxModel").textContent = ctx.model_label;
      $("heroCtxHeadroom").textContent = `${fmtTokens(ctx.headroom_tokens)} free`;
    } else {
      $("heroCtxVal").textContent = "—";
      $("heroCtxSub").textContent = "No sessions with token logs yet";
      $("heroCtxPct").textContent = "0%";
      ring.style.strokeDashoffset = String(circ);
      $("heroCtxModel").textContent = "Idle";
      $("heroCtxHeadroom").textContent = "";
    }

    const q = data.quota;
    const fh = q.five_hour;
    const wk = q.weekly;
    const useWeekly = !fh.enabled || q.limiting_window === "weekly";
    const activeQ = useWeekly ? wk : fh;
    $("heroQuotaKicker").textContent = useWeekly ? "Remaining Usage (Weekly)" : "Remaining Usage (5H)";
    $("heroPlanBadge").textContent = q.plan_label.replace("Antigravity ", "");
    $("heroQuotaPct").textContent = `${activeQ.remaining_pct.toFixed(1)}% left`;
    $("heroQuotaSub").textContent = `${fmtTokens(activeQ.tokens_remaining)} / ${fmtTokens(activeQ.tokens_limit)} tokens left`;
    const bar = $("heroQuotaBar");
    bar.style.width = `${Math.max(2, activeQ.remaining_pct)}%`;
    bar.style.background = activeQ.remaining_pct < 15 ? "var(--rose)" : activeQ.remaining_pct < 30 ? "var(--amber)" : "linear-gradient(90deg,var(--emerald),var(--cyan))";
    $("heroQuotaReset").textContent = activeQ.reset_in_seconds > 0 ? `Resets in ${fmtDur(activeQ.reset_in_seconds)}` : "Window clear";
    $("heroBurnRate").textContent = useWeekly
      ? `${fmtTokens(wk.avg_tok_per_day)}/day`
      : `${fmtTokens(fh.burn_tok_per_min)} tok/min`;

    const s = data.summary;
    $("heroCostVal").textContent = fmtUsd(s.total_cost);
    $("heroCacheSaved").textContent = `Saved ${fmtUsd(s.cache_savings)}`;
    $("heroCostSub").textContent = `Without cache: ${fmtUsd(s.uncached_equivalent_cost)}`;
    $("heroCostSplit").innerHTML = `<span>In ${fmtUsd(s.input_cost)}</span><span>Cache ${fmtUsd(s.cache_read_cost)}</span><span>Out ${fmtUsd(s.output_cost)}</span>`;

    $("heroTokVal").textContent = fmtTokens(s.total_tokens);
    $("heroCacheHit").textContent = `${s.cache_hit_rate.toFixed(1)}% cache hit`;
    $("heroTokSub").textContent = `${s.range_steps.toLocaleString()} steps · ${s.range_sessions} sessions · ${s.range_prompts} prompts`;
    const segs = $("heroTokBar").children;
    const tot = Math.max(1, s.total_tokens);
    segs[0].style.width = (s.cache_read_tokens / tot * 100) + "%";
    segs[1].style.width = (s.input_tokens / tot * 100) + "%";
    segs[2].style.width = (s.output_tokens / tot * 100) + "%";
  }

  function renderContextInspector(data) {
    const convs = data.conversations || [];
    const sel = $("convSelect");
    if (!convs.length) {
      sel.innerHTML = `<option>No sessions found</option>`;
      $("ctxChartBox").innerHTML = `<div class="empty-state">No Antigravity transcripts with token metrics found yet.</div>`;
      $("ctxStatStrip").innerHTML = "";
      return;
    }

    if (!selectedConvId || !convs.some((c) => c.id === selectedConvId)) {
      selectedConvId = convs[0].id;
    }
    sel.innerHTML = convs.map((c) => {
      const dot = c.is_live ? "● " : "";
      return `<option value="${esc(c.id)}" ${c.id === selectedConvId ? "selected" : ""}>${dot}${esc(c.title.slice(0, 38))} (${esc(c.workspace)}) · ${c.current_pct.toFixed(1)}%</option>`;
    }).join("");

    const conv = convs.find((c) => c.id === selectedConvId) || convs[0];
    const pts = conv.series || [];
    const W = 960, H = 228, padL = 56, padR = 20, padT = 18, padB = 28;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const cfg = data.config;

    const maxSeries = Math.max(1, ...pts.map((p) => p.context_tokens));
    const yMax = ctxScale === "full" ? conv.context_limit : Math.min(conv.context_limit, Math.max(maxSeries * 1.18, 25_000));

    const xOf = (i) => padL + (pts.length <= 1 ? plotW / 2 : (i / (pts.length - 1)) * plotW);
    const yOf = (v) => padT + plotH - Math.min(1, v / yMax) * plotH;

    let lineD = "";
    let areaD = "";
    pts.forEach((p, i) => {
      const x = xOf(i).toFixed(1);
      const y = yOf(p.context_tokens).toFixed(1);
      lineD += (i === 0 ? `M${x},${y}` : ` L${x},${y}`);
    });
    if (pts.length) {
      areaD = `${lineD} L${xOf(pts.length - 1).toFixed(1)},${(padT + plotH).toFixed(1)} L${xOf(0).toFixed(1)},${(padT + plotH).toFixed(1)} Z`;
    }

    // Horizontal grid lines
    let gridHtml = "";
    for (let g = 0; g <= 4; g++) {
      const frac = g / 4;
      const val = yMax * frac;
      const y = (padT + plotH - frac * plotH).toFixed(1);
      gridHtml += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="currentColor" stroke-opacity="0.08" stroke-dasharray="${g === 0 ? "" : "3 4"}"/>`;
      gridHtml += `<text x="${padL - 8}" y="${Number(y) + 4}" text-anchor="end" fill="var(--text-3)" font-size="10.5" font-family="var(--font-mono)">${fmtTokens(val)}</text>`;
    }

    // Warn / Critical lines if visible in scale
    let threshHtml = "";
    const warnVal = conv.context_limit * (cfg.context_warn_pct / 100);
    const critVal = conv.context_limit * (cfg.context_critical_pct / 100);
    if (warnVal <= yMax) {
      const wy = yOf(warnVal).toFixed(1);
      threshHtml += `<line x1="${padL}" y1="${wy}" x2="${W - padR}" y2="${wy}" stroke="var(--amber)" stroke-opacity="0.55" stroke-dasharray="5 5"/>`;
      threshHtml += `<text x="${W - padR}" y="${Number(wy) - 4}" text-anchor="end" fill="var(--amber)" font-size="10" font-family="var(--font-mono)">WARN ${cfg.context_warn_pct}%</text>`;
    }
    if (critVal <= yMax) {
      const cy = yOf(critVal).toFixed(1);
      threshHtml += `<line x1="${padL}" y1="${cy}" x2="${W - padR}" y2="${cy}" stroke="var(--rose)" stroke-opacity="0.6" stroke-dasharray="5 5"/>`;
      threshHtml += `<text x="${W - padR}" y="${Number(cy) - 4}" text-anchor="end" fill="var(--rose)" font-size="10" font-family="var(--font-mono)">CRITICAL ${cfg.context_critical_pct}%</text>`;
    }

    // Checkpoint compaction markers
    let cpHtml = "";
    pts.forEach((p, i) => {
      if (p.is_checkpoint) {
        const x = xOf(i).toFixed(1);
        cpHtml += `<line x1="${x}" y1="${padT}" x2="${x}" y2="${padT + plotH}" stroke="var(--amber)" stroke-width="1.3" stroke-dasharray="3 3" stroke-opacity="0.85"/>`;
        cpHtml += `<rect x="${Number(x) - 27}" y="${padT + 2}" width="54" height="16" rx="4" fill="var(--amber-soft)" stroke="var(--amber)" stroke-opacity="0.5"/>`;
        cpHtml += `<text x="${x}" y="${padT + 13}" text-anchor="middle" fill="var(--amber)" font-size="9" font-weight="700" font-family="var(--font-mono)">COMPACT</text>`;
      }
    });

    // X-axis step labels
    let xLblHtml = "";
    const stepTicks = Math.min(6, pts.length);
    for (let t = 0; t < stepTicks; t++) {
      const idx = stepTicks === 1 ? 0 : Math.round((t / (stepTicks - 1)) * (pts.length - 1));
      const x = xOf(idx).toFixed(1);
      xLblHtml += `<text x="${x}" y="${H - 7}" text-anchor="middle" fill="var(--text-3)" font-size="10.5" font-family="var(--font-mono)">Step ${pts[idx].step}</text>`;
    }

    // Hover hit targets
    let hitHtml = "";
    const slotW = Math.max(6, plotW / Math.max(1, pts.length));
    pts.forEach((p, i) => {
      const x = xOf(i);
      const y = yOf(p.context_tokens);
      hitHtml += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${p.is_checkpoint ? 4.5 : 2.8}" fill="${p.is_checkpoint ? "var(--amber)" : "#22d3ee"}" opacity="${pts.length > 60 && !p.is_checkpoint ? 0.55 : 0.95}"/>`;
      hitHtml += `<rect class="ctx-hit" data-idx="${i}" x="${(x - slotW / 2).toFixed(1)}" y="${padT}" width="${slotW.toFixed(1)}" height="${plotH}" fill="transparent" style="cursor:crosshair"/>`;
    });

    $("ctxChartBox").innerHTML = `
      <svg class="chart-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" style="height:228px">
        <defs>
          <linearGradient id="ctxGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#6366f1" stop-opacity="0.38"/>
            <stop offset="100%" stop-color="#22d3ee" stop-opacity="0.02"/>
          </linearGradient>
        </defs>
        ${gridHtml}
        ${threshHtml}
        <path d="${areaD}" fill="url(#ctxGrad)"/>
        <path d="${lineD}" fill="none" stroke="url(#ctxLineGrad)" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>
        <defs>
          <linearGradient id="ctxLineGrad" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#6366f1"/>
            <stop offset="100%" stop-color="#22d3ee"/>
          </linearGradient>
        </defs>
        ${cpHtml}
        ${xLblHtml}
        ${hitHtml}
      </svg>`;

    $("ctxChartBox").querySelectorAll(".ctx-hit").forEach((el) => {
      el.addEventListener("mousemove", (evt) => {
        const p = pts[Number(el.dataset.idx)];
        const timeStr = p.ts ? new Date(p.ts).toLocaleString() : "";
        showTip(evt, `
          <div class="tt-title">Step #${p.step} ${p.is_checkpoint ? "· ⚡ Compaction" : ""}</div>
          <div style="font-size:11px;color:var(--text-3);margin-bottom:5px">${esc(timeStr)}</div>
          <div class="tt-row"><span>Context Fill</span><strong>${fmtTokens(p.context_tokens)} (${p.pct.toFixed(1)}%)</strong></div>
          <div class="tt-row"><span>Cache Read</span><strong>${fmtTokens(p.cache_read_tokens)}</strong></div>
          <div class="tt-row"><span>New Input</span><strong>${fmtTokens(p.input_tokens)}</strong></div>
          <div class="tt-row"><span>Output</span><strong>${fmtTokens(p.output_tokens)}</strong></div>
          <div class="tt-row"><span>Model</span><strong>${esc(p.model)}</strong></div>
        `);
      });
      el.addEventListener("mouseleave", hideTip);
    });

    const cColor = meterColor(conv.current_pct, cfg.context_warn_pct, cfg.context_critical_pct);
    $("ctxStatStrip").innerHTML = `
      <div><div class="mini-stat-label">Current Context</div><div class="mini-stat-val mono" style="color:${cColor}">${fmtTokens(conv.current_context)} (${conv.current_pct.toFixed(1)}%)</div></div>
      <div><div class="mini-stat-label">Peak Context</div><div class="mini-stat-val mono">${fmtTokens(conv.peak_context)} (${conv.peak_pct.toFixed(1)}%)</div></div>
      <div><div class="mini-stat-label">Headroom Left</div><div class="mini-stat-val mono">${fmtTokens(conv.headroom_tokens)} / ${fmtTokens(conv.context_limit)}</div></div>
      <div><div class="mini-stat-label">Compactions</div><div class="mini-stat-val mono">${conv.compactions}</div></div>
      <div><div class="mini-stat-label">Session API Cost</div><div class="mini-stat-val mono">${fmtUsd(conv.cost)}</div></div>
      <div><div class="mini-stat-label">Session Cache Hit</div><div class="mini-stat-val mono">${conv.cache_hit_rate.toFixed(1)}%</div></div>
    `;
  }

  function renderQuotaMeters(data) {
    const q = data.quota;
    const fh = q.five_hour;
    const wk = q.weekly;

    const fhColor = meterColor(fh.used_pct, 70, 85);
    const wkColor = meterColor(wk.used_pct, 75, 90);

    const runwayText = fh.projected_exhaustion_seconds
      ? `At current burn: ~${fmtDur(fh.projected_exhaustion_seconds)} runway`
      : `Burn rate: ${fmtTokens(fh.burn_tok_per_min)} tok/min`;

    const fiveHourHtml = fh.enabled
      ? `
      <div class="quota-item">
        <div class="quota-head">
          <span class="quota-name">5-Hour Rolling Window <span class="badge badge-indigo" style="margin-left:6px">${esc(q.plan_label)}</span></span>
          <span class="quota-pct mono" style="color:${fhColor}">${fh.remaining_pct.toFixed(1)}% left</span>
        </div>
        <div class="bar-track lg"><div class="bar-fill" style="width:${Math.max(2, fh.remaining_pct)}%;background:${fhColor}"></div></div>
        <div class="quota-meta mono">
          <span>${fmtTokens(fh.tokens_used)} / ${fmtTokens(fh.tokens_limit)} tokens (${fmtTokens(fh.tokens_remaining)} left)</span>
          <span>${fh.reset_in_seconds > 0 ? "Resets in " + fmtDur(fh.reset_in_seconds) : "Ready"}</span>
        </div>
        <div class="quota-meta" style="margin-top:4px;color:var(--text-3)">
          <span>${runwayText}</span>
          <span class="mono">${fh.steps.toLocaleString()} steps · ${fmtTokens(fh.burn_tok_per_min)} tok/min</span>
        </div>
      </div>`
      : `
      <div class="quota-item">
        <div class="quota-head">
          <span class="quota-name">5-Hour Rolling Window <span class="badge badge-indigo" style="margin-left:6px">${esc(q.plan_label)}</span></span>
          <span class="badge badge-amber">Weekly-only tier</span>
        </div>
        <div style="font-size:12px;color:var(--text-2);margin-top:4px;">
          The Free tier refreshes once per week without a 5-hour rolling window. Switch to Pro or Ultra in <strong>Edit Limits</strong> to track 5-hour windows.
        </div>
      </div>`;

    $("quotaMeters").innerHTML = `
      ${fiveHourHtml}
      <div class="quota-item">
        <div class="quota-head">
          <span class="quota-name">Weekly Rate Limit (7-Day Rolling)</span>
          <span class="quota-pct mono" style="color:${wkColor}">${wk.remaining_pct.toFixed(1)}% left</span>
        </div>
        <div class="bar-track lg"><div class="bar-fill" style="width:${Math.max(2, wk.remaining_pct)}%;background:${wkColor}"></div></div>
        <div class="quota-meta mono">
          <span>${fmtTokens(wk.tokens_used)} / ${fmtTokens(wk.tokens_limit)} tokens (${fmtTokens(wk.tokens_remaining)} left)</span>
          <span>${wk.reset_in_seconds > 0 ? "Resets in " + fmtDur(wk.reset_in_seconds) : "Ready"}</span>
        </div>
        <div class="quota-meta" style="margin-top:4px;color:var(--text-3)">
          <span>Weekly ceiling overrides 5H refreshes when exhausted</span>
          <span class="mono">${wk.steps.toLocaleString()} steps · ${fmtTokens(wk.avg_tok_per_day)}/day</span>
        </div>
      </div>
    `;
  }

  function renderTokenTypes(data) {
    const types = data.token_types || [];
    const s = data.summary;
    const isCost = typeMode === "cost";
    const total = isCost ? s.total_cost : s.total_tokens;

    // SVG Donut
    const R = 68, C = 2 * Math.PI * R;
    let offset = 0;
    const slices = types.map((t) => {
      const val = isCost ? t.cost : t.tokens;
      const frac = total > 0 ? val / total : 0;
      const len = frac * C;
      const seg = `<circle cx="92" cy="92" r="${R}" fill="none" stroke="${t.color}" stroke-width="20"
        stroke-dasharray="${len.toFixed(2)} ${(C - len).toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}"
        transform="rotate(-90 92 92)"/>`;
      offset += len;
      return seg;
    }).join("");

    $("typeDonutBox").innerHTML = `
      <svg width="185" height="185" viewBox="0 0 184 184">
        <circle cx="92" cy="92" r="${R}" fill="none" stroke="rgba(148,163,184,0.14)" stroke-width="20"/>
        ${slices}
      </svg>
      <div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;pointer-events:none;">
        <div style="font-size:10.5px;text-transform:uppercase;letter-spacing:0.07em;color:var(--text-3)">${isCost ? "API Cost" : "Total"}</div>
        <div class="mono" style="font-size:19px;font-weight:700;margin-top:2px">${isCost ? fmtUsd(total) : fmtTokens(total)}</div>
      </div>
    `;

    $("typeTableBody").innerHTML = types.map((t) => `
      <tr>
        <td><span class="swatch" style="background:${t.color}"></span><strong>${esc(t.label)}</strong></td>
        <td class="right mono">${fmtTokens(t.tokens)}</td>
        <td class="right mono" style="color:var(--text-2)">${t.token_share.toFixed(1)}%</td>
        <td class="right mono"><strong>${fmtUsd(t.cost)}</strong></td>
        <td class="right mono" style="color:var(--text-2)">${t.cost_share.toFixed(1)}%</td>
        <td class="right mono" style="color:var(--text-3)">$${t.effective_per_1m.toFixed(2)}</td>
      </tr>
    `).join("");

    const cacheRow = types.find((t) => t.type === "cache_read") || { token_share: 0, cost_share: 0 };
    const outRow = types.find((t) => t.type === "output") || { token_share: 0, cost_share: 0 };
    $("typeInsight").innerHTML = `
      <span style="font-size:15px">⚡</span>
      <span><strong>Cache Read</strong> accounts for <strong class="mono">${cacheRow.token_share.toFixed(1)}%</strong> of tokens but only <strong class="mono">${cacheRow.cost_share.toFixed(1)}%</strong> of API cost — while <strong>Output</strong> is <strong class="mono">${outRow.token_share.toFixed(1)}%</strong> of tokens and <strong class="mono">${outRow.cost_share.toFixed(1)}%</strong> of spend.</span>
    `;
  }

  function renderModels(data) {
    const models = [...(data.models || [])];
    const isCost = modelMode === "cost";
    models.sort((a, b) => isCost ? (b.total_cost - a.total_cost) : (b.total_tokens - a.total_tokens));

    if (!models.length) {
      $("modelBars").innerHTML = `<div class="empty-state">No model usage in this time range.</div>`;
      $("modelTableBody").innerHTML = "";
      return;
    }

    const maxVal = Math.max(0.0001, ...models.map((m) => isCost ? m.total_cost : m.total_tokens));
    $("modelBars").innerHTML = models.slice(0, 6).map((m) => {
      const total = isCost ? m.total_cost : m.total_tokens;
      const widthPct = Math.max(2, (total / maxVal) * 100);
      const cachePart = isCost ? m.cache_read_cost : m.cache_read_tokens;
      const inpPart = isCost ? m.input_cost : m.input_tokens;
      const outPart = isCost ? m.output_cost : m.output_tokens;
      const denom = Math.max(0.00001, cachePart + inpPart + outPart);
      return `
        <div class="model-bar-row">
          <div class="model-bar-name" title="${esc(m.id)}">${esc(m.label)}</div>
          <div class="bar-track lg">
            <div style="display:flex;width:${widthPct.toFixed(1)}%;height:100%;border-radius:999px;overflow:hidden;">
              <div class="bar-seg" style="width:${(cachePart / denom * 100).toFixed(1)}%;background:#22d3ee"></div>
              <div class="bar-seg" style="width:${(inpPart / denom * 100).toFixed(1)}%;background:#6366f1"></div>
              <div class="bar-seg" style="width:${(outPart / denom * 100).toFixed(1)}%;background:#f59e0b"></div>
            </div>
          </div>
          <div class="right mono" style="font-weight:600">${isCost ? fmtUsd(m.total_cost) : fmtTokens(m.total_tokens)}</div>
        </div>
      `;
    }).join("");

    $("modelTableBody").innerHTML = models.map((m) => {
      const famBadge = m.family === "claude"
        ? `<span class="badge badge-amber" style="margin-left:6px">Claude</span>`
        : m.family === "gemini"
        ? `<span class="badge badge-indigo" style="margin-left:6px">Gemini</span>`
        : "";
      return `
        <tr>
          <td><strong>${esc(m.label)}</strong>${famBadge}</td>
          <td class="right mono" style="color:var(--text-2)">${fmtTokens(m.context_limit)}</td>
          <td class="right mono">${m.steps.toLocaleString()}</td>
          <td class="right mono">${fmtTokens(m.input_tokens)}</td>
          <td class="right mono" style="color:var(--cyan)">${fmtTokens(m.cache_read_tokens)}</td>
          <td class="right mono" style="color:var(--amber)">${fmtTokens(m.output_tokens)}</td>
          <td class="right mono">${m.cache_hit_rate.toFixed(1)}%</td>
          <td class="right mono"><strong>${m.priced ? fmtUsd(m.total_cost) : "Unpriced"}</strong></td>
          <td class="right mono" style="color:var(--text-2)">${(isCost ? m.cost_share : m.token_share).toFixed(1)}%</td>
        </tr>
      `;
    }).join("");
  }

  function renderTimeline(data) {
    const rows = data.timeline || [];
    const isHourly = currentRange === "5h" || currentRange === "24h";
    $("timelineTitle").textContent = isHourly
      ? "Hourly Token & API-Equivalent Cost Trend"
      : "Daily Token & API-Equivalent Cost Trend";

    if (!rows.length) {
      $("timelineChartBox").innerHTML = `<div class="empty-state">No activity in this time range.</div>`;
      return;
    }

    const isCost = timelineMode === "cost";
    const W = 960, H = 196, padL = 56, padR = 16, padT = 14, padB = 28;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const maxV = Math.max(isCost ? 0.05 : 1000, ...rows.map((r) => isCost ? r.cost : r.total_tokens));

    let grid = "";
    for (let g = 0; g <= 3; g++) {
      const frac = g / 3;
      const val = maxV * frac;
      const y = (padT + plotH - frac * plotH).toFixed(1);
      grid += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="currentColor" stroke-opacity="0.08" stroke-dasharray="${g === 0 ? "" : "3 4"}"/>`;
      grid += `<text x="${padL - 8}" y="${Number(y) + 4}" text-anchor="end" fill="var(--text-3)" font-size="10.5" font-family="var(--font-mono)">${isCost ? fmtUsd(val) : fmtTokens(val)}</text>`;
    }

    const slot = plotW / rows.length;
    const barW = Math.max(4, Math.min(34, slot * 0.66));
    const labelEvery = Math.max(1, Math.ceil(rows.length / 10));
    let bars = "";

    rows.forEach((r, i) => {
      const cx = padL + i * slot + slot / 2;
      const x = cx - barW / 2;
      if (isCost) {
        const h = (r.cost / maxV) * plotH;
        const y = padT + plotH - h;
        bars += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(1, h).toFixed(1)}" rx="3" fill="var(--indigo)" opacity="0.9"/>`;
      } else {
        const hCache = (r.cache_read_tokens / maxV) * plotH;
        const hIn = (r.input_tokens / maxV) * plotH;
        const hOut = (r.output_tokens / maxV) * plotH;
        let yCursor = padT + plotH;
        if (hCache > 0.3) {
          yCursor -= hCache;
          bars += `<rect x="${x.toFixed(1)}" y="${yCursor.toFixed(1)}" width="${barW.toFixed(1)}" height="${hCache.toFixed(1)}" fill="#22d3ee"/>`;
        }
        if (hIn > 0.3) {
          yCursor -= hIn;
          bars += `<rect x="${x.toFixed(1)}" y="${yCursor.toFixed(1)}" width="${barW.toFixed(1)}" height="${hIn.toFixed(1)}" fill="#6366f1"/>`;
        }
        if (hOut > 0.3) {
          yCursor -= hOut;
          bars += `<rect x="${x.toFixed(1)}" y="${yCursor.toFixed(1)}" width="${barW.toFixed(1)}" height="${hOut.toFixed(1)}" rx="2" fill="#f59e0b"/>`;
        }
      }
      if (i % labelEvery === 0 || i === rows.length - 1) {
        bars += `<text x="${cx.toFixed(1)}" y="${H - 7}" text-anchor="middle" fill="var(--text-3)" font-size="10" font-family="var(--font-mono)">${esc(r.label)}</text>`;
      }
      bars += `<rect class="tl-hit" data-idx="${i}" x="${(padL + i * slot).toFixed(1)}" y="${padT}" width="${slot.toFixed(1)}" height="${plotH}" fill="transparent" style="cursor:pointer"/>`;
    });

    $("timelineChartBox").innerHTML = `<svg class="chart-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" style="height:196px">${grid}${bars}</svg>`;
    $("timelineChartBox").querySelectorAll(".tl-hit").forEach((el) => {
      el.addEventListener("mousemove", (evt) => {
        const r = rows[Number(el.dataset.idx)];
        showTip(evt, `
          <div class="tt-title">${esc(r.key)}</div>
          <div class="tt-row"><span>API Cost</span><strong>${fmtUsd(r.cost)}</strong></div>
          <div class="tt-row"><span>Total Tokens</span><strong>${fmtTokens(r.total_tokens)}</strong></div>
          <div class="tt-row"><span>Cache Read</span><strong>${fmtTokens(r.cache_read_tokens)}</strong></div>
          <div class="tt-row"><span>Input</span><strong>${fmtTokens(r.input_tokens)}</strong></div>
          <div class="tt-row"><span>Output</span><strong>${fmtTokens(r.output_tokens)}</strong></div>
          <div class="tt-row"><span>Steps</span><strong>${r.steps}</strong></div>
        `);
      });
      el.addEventListener("mouseleave", hideTip);
    });
  }

  function renderWorkspaces(data) {
    const ws = data.workspaces || [];
    if (!ws.length) {
      $("wsTableBody").innerHTML = `<tr><td colspan="5" class="empty-state">No workspace data in this range.</td></tr>`;
      return;
    }
    $("wsTableBody").innerHTML = ws.slice(0, 8).map((w) => `
      <tr>
        <td><strong class="truncate" title="${esc(w.name)}">${esc(w.name)}</strong></td>
        <td class="right mono">${w.sessions}</td>
        <td class="right mono">${fmtTokens(w.total_tokens)}</td>
        <td class="right mono" style="color:var(--text-2)">${w.cache_hit_rate.toFixed(1)}%</td>
        <td class="right mono"><strong>${fmtUsd(w.cost)}</strong></td>
      </tr>
    `).join("");
  }

  function renderConversationsTable(data) {
    const convs = data.conversations || [];
    const cfg = data.config;
    if (!convs.length) {
      $("convTableBody").innerHTML = `<tr><td colspan="5" class="empty-state">No conversations found.</td></tr>`;
      return;
    }
    $("convTableBody").innerHTML = convs.slice(0, 8).map((c) => {
      const col = meterColor(c.current_pct, cfg.context_warn_pct, cfg.context_critical_pct);
      const isSel = c.id === selectedConvId;
      return `
        <tr class="clickable-row ${isSel ? "selected" : ""}" data-cid="${esc(c.id)}">
          <td>
            <span class="status-dot" style="background:${c.is_live ? "var(--emerald)" : "var(--text-3)"}"></span>
            <strong class="truncate" style="max-width:170px" title="${esc(c.title)}">${esc(c.title)}</strong>
            <div style="font-size:11px;color:var(--text-3);margin-left:13px">${esc(c.workspace)} · ${fmtRelTime(c.last_activity)}</div>
          </td>
          <td style="font-size:12px;color:var(--text-2)">${esc(c.model_label)}</td>
          <td class="right mono">
            <div style="color:${col};font-weight:600">${c.current_pct.toFixed(1)}%</div>
            <div style="font-size:10.5px;color:var(--text-3)">${fmtTokens(c.current_context)}</div>
          </td>
          <td class="right mono">${c.compactions}</td>
          <td class="right mono"><strong>${fmtUsd(c.cost)}</strong></td>
        </tr>
      `;
    }).join("");

    $("convTableBody").querySelectorAll("tr[data-cid]").forEach((row) => {
      row.addEventListener("click", () => {
        selectedConvId = row.dataset.cid;
        renderContextInspector(data);
        renderConversationsTable(data);
        $("contextSection").scrollIntoView({ behavior: "smooth", block: "nearest" });
      });
    });
  }

  function renderAll(data) {
    currentData = data;
    syncLivePill();
    $("lastUpdated").textContent = `Updated ${new Date(data.meta.scanned_at).toLocaleTimeString()} · ${data.meta.transcript_count} transcripts`;
    renderHero(data);
    renderContextInspector(data);
    renderQuotaMeters(data);
    renderTokenTypes(data);
    renderModels(data);
    renderTimeline(data);
    renderWorkspaces(data);
    renderConversationsTable(data);
  }

  async function loadData() {
    if (!LIVE_MODE && EMBEDDED_DATA) {
      renderAll(EMBEDDED_DATA[currentRange] || Object.values(EMBEDDED_DATA)[0]);
      return;
    }
    try {
      const res = await fetch(`/api/data?range=${encodeURIComponent(currentRange)}`, { cache: "no-store" });
      if (!res.ok) return;
      const data = await res.json();
      renderAll(data);
    } catch (err) {
      console.error("Failed to fetch usage data:", err);
    }
  }

  function scheduleRefresh() {
    if (refreshTimer) clearInterval(refreshTimer);
    if (!LIVE_MODE || !autoRefresh) return;
    const ms = Math.max(2000, (currentData?.config?.refresh_seconds || 5) * 1000);
    refreshTimer = setInterval(loadData, ms);
  }

  syncRangeButtons();
  loadData().then(() => scheduleRefresh());
})();
</script>
</body>
</html>
"""
