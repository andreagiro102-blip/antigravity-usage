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
<link rel="icon" href="data:,">
<title>Antigravity Usage</title>
<style>
:root {
  color-scheme: dark;
  --bg: #171a18;
  --text: #e9ede8;
  --muted: #a3ada5;
  --rule: #4a534d;
  --grid: #2a302c;
  --track: #2a302c;
  --trace: #e9ede8;
  --read: #5b7667;
  --write: #6fa6ba;
  --input: #93cfa9;
  --output: #e3a63f;
  --warn: #e3a63f;
  --crit: #f08072;
  --focus: #93cfa9;
  --side: 236px;
  --gap: 36px;
}
html[data-theme="light"] {
  color-scheme: light;
  --bg: #fbfcfa;
  --text: #17201a;
  --muted: #56635a;
  --rule: #9fb0a4;
  --grid: #dbe7de;
  --track: #dfe8e1;
  --trace: #17201a;
  --read: #a9c2b2;
  --write: #4d8ba1;
  --input: #2c7049;
  --output: #cf8412;
  --warn: #8f5800;
  --crit: #b3261e;
  --focus: #2c7049;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font: 14px/1.45 "Segoe UI", system-ui, -apple-system, Roboto, "Helvetica Neue", sans-serif;
  font-variant-numeric: tabular-nums;
  background: var(--bg);
  color: var(--text);
}
button, select, input { font: inherit; color: inherit; }
button { background: none; border: 0; cursor: pointer; }
:focus-visible { outline: 2px solid var(--focus); outline-offset: 3px; }
.page { max-width: 1240px; margin: 0 auto; padding: 0 28px 48px; }
.muted { color: var(--muted); }
.warn { color: var(--warn); }
.crit { color: var(--crit); }

header { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 20px; padding: 16px 0 14px; }
h1 { font-size: 15px; font-weight: 600; }
#status { color: var(--muted); text-align: left; }
#status:disabled { cursor: default; }
#status.crit { color: var(--crit); }
.actions { margin-left: auto; display: flex; gap: 18px; }
.actions button, .choice button { color: var(--muted); padding: 3px 0; }
.actions button:hover, .choice button:hover { color: var(--text); }
.choice { display: flex; gap: 16px; }
.choice button { border-bottom: 2px solid transparent; }
.choice button[aria-pressed="true"] { color: var(--text); border-color: currentColor; }

/* Every row hangs off the same left column: reading on the left, trace on the right. */
.row {
  display: grid;
  grid-template-columns: var(--side) minmax(0, 1fr);
  gap: 0 var(--gap);
  border-top: 1px solid var(--rule);
  padding: 18px 0 20px;
}
h2 { font-size: 14px; font-weight: 600; }
.big { font-size: 70px; line-height: 1.02; font-weight: 600; letter-spacing: -0.035em; margin-left: -3px; }
.mid { font-size: 34px; line-height: 1.2; font-weight: 600; letter-spacing: -0.02em; }
.side p { margin-top: 3px; }
.level { position: relative; height: 8px; margin: 14px 0 10px; background: var(--track); }
.level i { position: absolute; inset: 0 auto 0 0; background: var(--trace); }
.level b { position: absolute; top: -4px; bottom: -4px; width: 2px; background: var(--warn); }
.level b + b { background: var(--crit); }
.trace-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 6px 20px; margin-bottom: 8px; }
select {
  min-width: 0; width: 440px; max-width: 100%; padding: 5px 6px;
  background: var(--bg); border: 1px solid var(--rule); border-radius: 0; text-overflow: ellipsis;
}
.facts { display: flex; flex-wrap: wrap; gap: 2px 24px; margin-top: 8px; color: var(--muted); }
.facts strong { color: var(--text); font-weight: 600; }
.chart { min-width: 0; }
.chart svg { display: block; width: 100%; overflow: visible; }
.chart text { fill: var(--muted); font-size: 12px; }
.chart .hit { fill: transparent; }
.chart .hit:hover { fill: var(--text); fill-opacity: 0.08; }
.note { margin: 0 0 40px calc(var(--side) + var(--gap)); color: var(--muted); }

#typeKey { display: flex; flex-wrap: wrap; gap: 2px 20px; margin-bottom: 8px; }

.range { border-top: 3px solid var(--text); display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 6px 24px; padding: 12px 0; }
.range h2 { font-size: 20px; }
.table { overflow-x: auto; min-width: 0; }
table { width: 100%; border-collapse: collapse; }
th { font-weight: 400; color: var(--muted); text-align: left; padding: 0 0 6px 20px; white-space: nowrap; }
td { padding: 6px 0 6px 20px; border-top: 1px solid var(--grid); white-space: nowrap; }
th:first-child, td:first-child { padding-left: 0; }
.n { text-align: right; }
td.name { width: 30%; max-width: 0; min-width: 150px; overflow: hidden; text-overflow: ellipsis; }
td.bar { width: 28%; }
.stack { display: flex; height: 12px; }
.key { display: inline-block; width: 11px; height: 11px; margin-right: 8px; }
.read { background: var(--read); fill: var(--read); }
.write { background: var(--write); fill: var(--write); }
.input { background: var(--input); fill: var(--input); }
.output { background: var(--output); fill: var(--output); }
#sessions .name button { max-width: 100%; overflow: hidden; text-overflow: ellipsis; text-align: left; text-decoration: underline; text-decoration-color: var(--rule); text-underline-offset: 3px; }
#sessions .name button:hover { text-decoration-color: currentColor; }
#sessions .name button:focus-visible { outline-offset: -2px; }
#sessions tr[aria-current] { box-shadow: inset 3px 0 0 var(--text); }
#sessions tr[aria-current] .name { padding-left: 12px; font-weight: 600; }
.empty { color: var(--muted); padding: 24px 0; }
footer { border-top: 1px solid var(--rule); padding-top: 14px; color: var(--muted); }

#tip {
  position: fixed; z-index: 5; pointer-events: none; visibility: hidden; min-width: 190px;
  background: var(--bg); border: 1px solid var(--text); padding: 8px 10px; font-size: 13px;
}
#tip div { display: flex; justify-content: space-between; gap: 18px; }

dialog { margin: auto; width: min(420px, calc(100vw - 32px)); background: var(--bg); color: var(--text); border: 1px solid var(--text); padding: 22px; }
dialog::backdrop { background: rgba(0, 0, 0, 0.55); }
dialog h2 { font-size: 18px; margin-bottom: 12px; }
dialog label { display: flex; justify-content: space-between; align-items: center; gap: 16px; padding: 6px 0; }
dialog input { width: 90px; padding: 5px 6px; text-align: right; background: var(--bg); border: 1px solid var(--rule); }
dialog footer { border: 0; display: flex; justify-content: flex-end; gap: 20px; }
dialog footer button { padding: 6px 0; }
#saveSettings { background: var(--text); color: var(--bg); padding: 6px 16px; }

@media (max-width: 820px) {
  .page { padding: 0 16px 32px; }
  .row { grid-template-columns: minmax(0, 1fr); gap: 14px; }
  .note { margin-left: 0; }
  .actions { margin-left: 0; width: 100%; }
}
@media (max-width: 640px) {
  .opt { display: none; }
  th, td { padding-left: 12px; }
  td.name { width: 44%; min-width: 0; }
  td.bar { width: 24%; }
}
</style>
</head>
<body>
<div class="page">
<header>
  <h1>Antigravity Usage</h1>
  <button id="status" type="button">Loading</button>
  <div class="actions">
    <button id="refreshBtn" type="button">Refresh</button>
    <button id="themeBtn" type="button">Light</button>
    <button id="exportBtn" type="button" title="Download the current data as JSON">JSON</button>
    <button id="settingsBtn" type="button">Settings</button>
  </div>
</header>

<main>
  <section class="row" id="context">
    <div class="side" id="contextSide"></div>
    <div class="chart">
      <div class="trace-head">
        <select id="convSelect" aria-label="Session"></select>
        <div class="choice" id="scaleChoice" role="group" aria-label="Chart scale">
          <button type="button" data-v="auto" aria-pressed="true">Fit</button>
          <button type="button" data-v="full" aria-pressed="false">Full window</button>
        </div>
      </div>
      <div id="contextChart"></div>
      <div class="facts" id="contextFacts"></div>
    </div>
  </section>
  <section class="row" id="fiveHour">
    <div class="side" id="fiveHourSide"></div>
    <div class="chart" id="fiveHourChart"></div>
  </section>
  <section class="row" id="week">
    <div class="side" id="weekSide"></div>
    <div class="chart" id="weekChart"></div>
  </section>
  <p class="note"><span id="typeKey"></span>Antigravity does not write your remaining quota to its logs. Run <code>/usage</code> there to see it.</p>

  <div class="range">
    <h2>Cost and tokens</h2>
    <div class="choice" id="rangeChoice" role="group" aria-label="Time range">
      <button type="button" data-v="5h">5 hours</button>
      <button type="button" data-v="24h">24 hours</button>
      <button type="button" data-v="7d">7 days</button>
      <button type="button" data-v="30d">30 days</button>
      <button type="button" data-v="all">All</button>
    </div>
  </div>
  <section class="row">
    <div class="side" id="costSide"></div>
    <div class="chart">
      <div class="trace-head">
        <h2 id="timelineTitle">Per day</h2>
        <div class="choice" id="timelineChoice" role="group" aria-label="Chart unit">
          <button type="button" data-v="tokens" aria-pressed="true">Tokens</button>
          <button type="button" data-v="cost" aria-pressed="false">Cost</button>
        </div>
      </div>
      <div id="timelineChart"></div>
    </div>
  </section>
  <section class="row">
    <div class="side"><h2>Token types</h2><p class="muted opt">Bars show each type's share of the cost.</p></div>
    <div class="table" id="types"></div>
  </section>
  <section class="row">
    <div class="side"><h2>Models</h2><p class="muted">Bars show cost, split by token type.</p></div>
    <div class="table" id="models"></div>
  </section>
  <section class="row">
    <div class="side"><h2>Workspaces</h2></div>
    <div class="table" id="workspaces"></div>
  </section>
  <section class="row">
    <div class="side"><h2>Recent sessions</h2><p class="muted">Pick one to see its context at the top. Not limited to the time range.</p></div>
    <div class="table" id="sessions"></div>
  </section>
</main>
<footer>Version __VERSION__. Costs are estimates from API list prices.</footer>
</div>

<div id="tip"></div>

<dialog id="settings" aria-labelledby="settingsTitle">
  <h2 id="settingsTitle">Settings</h2>
  <label>Context warning at (%) <input id="inpWarn" type="number" min="1" max="99"></label>
  <label>Context critical at (%) <input id="inpCrit" type="number" min="1" max="100"></label>
  <label>Refresh every (seconds) <input id="inpRefresh" type="number" min="2" max="300"></label>
  <footer>
    <button id="cancelSettings" type="button">Cancel</button>
    <button id="saveSettings" type="button">Save</button>
  </footer>
</dialog>

<script>
(() => {
  const LIVE_MODE = __LIVE_MODE__;
  const EMBEDDED_DATA = __EMBEDDED_DATA__;
  let range = "__DEFAULT_RANGE__";
  let data = null;
  let pickedConv = "";      // empty means: follow the latest session
  let scale = "auto";
  let timelineMode = "tokens";
  let autoRefresh = LIVE_MODE;
  let unreachable = false;
  let timer = null;

  const $ = (id) => document.getElementById(id);
  const TYPES = [
    ["read", "cache_read", "Cache read"],
    ["write", "cache_write", "Cache write"],
    ["input", "input", "Input"],
    ["output", "output", "Output"],
  ];

  function fmt(n) {
    n = Number(n || 0);
    if (n >= 1e9) return (n / 1e9).toFixed(2) + "B";
    if (n >= 1e6) return (n / 1e6).toFixed(2) + "M";
    if (n >= 1e3) return (n / 1e3).toFixed(1) + "K";
    return String(Math.round(n));
  }
  const fmtAxis = (n) => fmt(n).replace(/\.0+(?=[KMB])|(\.\d)0(?=[KMB])/, "$1");
  function usd(v) {
    v = Number(v || 0);
    return "$" + v.toLocaleString("en-US", { minimumFractionDigits: v >= 1000 ? 0 : 2, maximumFractionDigits: v >= 1000 ? 0 : 2 });
  }
  function dur(sec) {
    const d = Math.floor(sec / 86400), h = Math.floor((sec % 86400) / 3600), m = Math.floor((sec % 3600) / 60);
    return d ? `${d}d ${h}h` : h ? `${h}h ${m}m` : `${m}m`;
  }
  function ago(iso) {
    const s = Math.max(0, (new Date(data.meta.now) - new Date(iso)) / 1000);
    return s < 60 ? "just now" : (s < 3600 ? Math.floor(s / 60) + "m" : s < 86400 ? Math.floor(s / 3600) + "h" : Math.floor(s / 86400) + "d") + " ago";
  }
  const plural = (n, w) => `${Number(n).toLocaleString("en-US")} ${w}${n === 1 ? "" : "s"}`;
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const clock = (d) => new Date(d).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const pct = (v) => Number(v).toFixed(1) + "%";
  function level(p) {
    return p >= data.config.context_critical_pct ? "crit" : p >= data.config.context_warn_pct ? "warn" : "";
  }

  // Charts are drawn at the real pixel width, so text keeps its shape on a phone.
  function axis(max, want) {
    const raw = max / want, mag = 10 ** Math.floor(Math.log10(raw));
    const step = [1, 2, 2.5, 5, 10].find((k) => k * mag >= raw) * mag;
    const top = Math.ceil(max / step - 1e-9) * step;
    return { top, ticks: Array.from({ length: Math.round(top / step) + 1 }, (_, i) => i * step) };
  }
  const PAD = { l: 46, r: 2, t: 10, b: 22 };
  function frame(box, height, max, want, label) {
    const w = Math.max(240, box.clientWidth), pw = w - PAD.l - PAD.r, ph = height - PAD.t - PAD.b;
    const { top, ticks } = axis(max, want);
    const y = (v) => PAD.t + ph - Math.min(1, v / top) * ph;
    const grid = ticks.map((t) => `<line x1="${PAD.l}" x2="${w - PAD.r}" y1="${y(t)}" y2="${y(t)}" stroke="var(${t ? "--grid" : "--rule"})"/>
      <text x="${PAD.l - 8}" y="${y(t) + 4}" text-anchor="end">${label(t)}</text>`).join("");
    return { w, pw, ph, y, grid, height, svg: (inner, name) => `<svg viewBox="0 0 ${w} ${height}" height="${height}" role="img" aria-label="${esc(name)}">${grid}${inner}</svg>` };
  }
  function xLabel(f, x, text) {
    const anchor = x < PAD.l + 24 ? "start" : x > f.w - 30 ? "end" : "middle";
    return `<text x="${x}" y="${f.height - 4}" text-anchor="${anchor}">${esc(text)}</text>`;
  }
  function wireTips(box, html) {
    box.querySelectorAll(".hit").forEach((el) => {
      el.addEventListener("pointermove", (e) => {
        const tip = $("tip");
        tip.innerHTML = html(Number(el.dataset.i));
        tip.style.visibility = "visible";
        const w = tip.offsetWidth, h = tip.offsetHeight;
        tip.style.left = Math.max(8, e.clientX + 14 + w > innerWidth ? e.clientX - w - 14 : e.clientX + 14) + "px";
        tip.style.top = Math.max(8, e.clientY + 14 + h > innerHeight ? e.clientY - h - 14 : e.clientY + 14) + "px";
      });
      el.addEventListener("pointerleave", () => { $("tip").style.visibility = "hidden"; });
    });
  }
  const tipRows = (title, rows) => `<strong>${esc(title)}</strong>` + rows.map(([k, v]) => `<div><span class="muted">${k}</span><span>${esc(v)}</span></div>`).join("");
  const typeRows = (o) => TYPES.filter(([, k]) => k !== "cache_write" || o.cache_write_tokens).map(([, k, name]) => [name, fmt(o[k + "_tokens"])]);

  function stackedBars(box, rows, height, want, opts) {
    const cost = opts.cost;
    const value = (r) => (cost ? r.cost : r.total_tokens);
    const f = frame(box, height, Math.max(cost ? 0.01 : 1000, ...rows.map(value)), want, cost ? usd : fmtAxis);
    const slot = f.pw / rows.length, gap = Math.min(slot * 0.25, 14), bw = Math.min(slot - gap, 64);
    let out = "";
    rows.forEach((r, i) => {
      const x = PAD.l + i * slot + (slot - bw) / 2;
      let base = 0;
      const parts = cost ? [["input", r.cost]] : TYPES.map(([c, k]) => [c, r[k + "_tokens"]]);
      parts.forEach(([c, v]) => {
        if (v > 0) out += `<rect class="${c}" x="${x.toFixed(1)}" y="${f.y(base + v).toFixed(1)}" width="${bw.toFixed(1)}" height="${(f.y(base) - f.y(base + v)).toFixed(1)}"/>`;
        base += v;
      });
      out += `<rect class="hit" data-i="${i}" x="${(PAD.l + i * slot).toFixed(1)}" y="${PAD.t}" width="${slot.toFixed(1)}" height="${f.ph}"/>`;
    });
    box.innerHTML = f.svg(opts.labels(f, slot) + out, opts.name);
    wireTips(box, (i) => opts.tip(rows[i]));
  }

  function currentConv() {
    const list = data.conversations;
    return list.find((c) => c.id === pickedConv) || list[0];
  }

  function renderContext() {
    const c = currentConv();
    const sel = $("convSelect");
    const options = `<option value="">Latest session</option>` + data.conversations.map((v) =>
      `<option value="${esc(v.id)}">${esc(v.title)} (${esc(v.workspace)}), ${pct(v.current_pct)}</option>`).join("");
    // Rewriting an open list would close it, so leave it alone while it has focus.
    if (document.activeElement !== sel || !sel.options.length) sel.innerHTML = options;
    if (!data.conversations.some((v) => v.id === pickedConv)) pickedConv = "";
    sel.value = pickedConv;
    if (!c) {
      $("contextSide").innerHTML = `<h2>Context</h2><p class="muted">No sessions yet</p>`;
      $("contextChart").innerHTML = `<p class="empty">No token counts found in the Antigravity logs. Start a session and this fills in.</p>`;
      $("contextFacts").innerHTML = "";
      return;
    }
    const cfg = data.config, lv = level(c.current_pct);
    $("contextSide").innerHTML = `
      <h2>Context in use</h2>
      <div class="big ${lv}">${pct(c.current_pct)}</div>
      <div class="level"><i style="width:${c.current_pct}%"></i><b style="left:${cfg.context_warn_pct}%" title="Warning"></b><b style="left:${cfg.context_critical_pct}%" title="Critical"></b></div>
      <p><strong>${fmt(c.headroom_tokens)}</strong> tokens left of ${fmtAxis(c.context_limit)}</p>
      <p class="muted">${esc(c.title)}</p>
      <p class="muted">${esc(c.model_label)}, ${ago(c.last_activity)}</p>`;
    $("contextFacts").innerHTML = [
      [fmt(c.peak_context), "at its fullest"], [c.compactions, c.compactions === 1 ? "compaction" : "compactions"],
      [usd(c.cost), "this session"], [pct(c.cache_hit_rate), "of input from cache"],
    ].map(([v, k]) => `<span><strong>${v}</strong> ${k}</span>`).join("");

    const pts = c.series, box = $("contextChart");
    const peak = Math.max(...pts.map((p) => p.context_tokens));
    const f = frame(box, 214, scale === "full" ? c.context_limit : Math.max(peak * 1.05, 1000), 4, fmtAxis);
    const x = (i) => PAD.l + (pts.length < 2 ? f.pw / 2 : (i / (pts.length - 1)) * (f.pw - 5));
    const line = pts.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${f.y(p.context_tokens).toFixed(1)}`).join("");
    let out = "";
    [["warn", "warning"], ["critical", "critical"]].forEach(([k, name]) => {
      const v = c.context_limit * cfg[`context_${k}_pct`] / 100, col = k === "warn" ? "--warn" : "--crit";
      if (f.y(v) > PAD.t) out += `<line x1="${PAD.l}" x2="${f.w - PAD.r}" y1="${f.y(v)}" y2="${f.y(v)}" stroke="var(${col})"/><text x="${PAD.l + 6}" y="${f.y(v) - 4}" style="fill:var(${col})">${name}</text>`;
    });
    let lastMark = -99;
    pts.forEach((p, i) => {
      if (!p.is_checkpoint) return;
      out += `<line x1="${x(i)}" x2="${x(i)}" y1="${PAD.t}" y2="${PAD.t + f.ph}" stroke="var(--muted)" stroke-dasharray="2 3"/>`;
      if (x(i) - lastMark > 76 && x(i) < f.w - 76) {
        out += `<text x="${x(i) + 6}" y="${PAD.t + 10}">compacted</text>`;
        lastMark = x(i);
      }
    });
    out += `<path d="${line}" fill="none" stroke="var(--trace)" stroke-width="2" stroke-linejoin="round"/>`;
    out += `<circle cx="${x(pts.length - 1)}" cy="${f.y(pts.at(-1).context_tokens)}" r="4" fill="var(--trace)"/>`;
    const slot = f.pw / pts.length;
    pts.forEach((p, i) => { out += `<rect class="hit" data-i="${i}" x="${(x(i) - slot / 2).toFixed(1)}" y="${PAD.t}" width="${slot.toFixed(1)}" height="${f.ph}"/>`; });
    out += xLabel(f, x(0), "step " + pts[0].step);
    if (pts.length > 1) out += xLabel(f, f.w - PAD.r, "step " + pts.at(-1).step);
    box.innerHTML = f.svg(out, `Context size at each step, now ${pct(c.current_pct)}`);
    wireTips(box, (i) => {
      const p = pts[i];
      return tipRows(`Step ${p.step}${p.is_checkpoint ? ", compacted" : ""}`, [["Time", new Date(p.ts).toLocaleString()], ["Context", `${fmt(p.context_tokens)} (${pct(p.pct)})`], ...typeRows(p), ["Model", p.model]]);
    });
  }

  function renderWindow(id, title, win, rate, unit) {
    $(id + "Side").innerHTML = `<h2>${title}</h2>
      <div class="mid">${fmt(win.tokens_used)}</div>
      <p>tokens, ${fmt(rate)} ${unit}</p>
      <p class="muted">${plural(win.steps, "step")} in ${plural(win.sessions, "session")}</p>
      ${win.steps ? `<p class="muted">Oldest drops out in ${dur(win.oldest_drops_in_seconds)}</p>` : ""}`;
    const box = $(id + "Chart"), hours = win.bucket_minutes < 60;
    const start = new Date(win.buckets[0].start), end = new Date(data.meta.now);
    stackedBars(box, win.buckets, 132, 2, {
      name: `Tokens in the ${title.toLowerCase()}`,
      labels: (f) => {
        const at = (d) => PAD.l + (d - start) / (end - start) * f.pw;
        let out = xLabel(f, f.w - PAD.r, "now");
        const d = new Date(start);
        if (hours) d.setHours(d.getHours() + 1, 0, 0, 0); else d.setHours(24, 0, 0, 0);
        const narrow = f.w < 480;
        while (d < end) {
          const x = at(d);
          out += `<line x1="${x}" x2="${x}" y1="${PAD.t}" y2="${PAD.t + f.ph}" stroke="var(--grid)"/>`;
          if (x < f.w - 60) out += xLabel(f, x, hours ? clock(d) : d.toLocaleDateString("en-US", narrow ? { weekday: "short" } : { weekday: "short", day: "numeric" }));
          if (hours) d.setHours(d.getHours() + 1); else d.setDate(d.getDate() + 1);
        }
        return out;
      },
      tip: (b) => {
        const s = new Date(b.start), e = new Date(+s + win.bucket_minutes * 60000);
        const day = hours ? "" : s.toLocaleDateString("en-US", { weekday: "short" }) + " ";
        return tipRows(`${day}${clock(s)} to ${clock(e)}`, [["Tokens", fmt(b.total_tokens)], ...typeRows(b)]);
      },
    });
  }

  function renderCost() {
    const s = data.summary;
    $("typeKey").innerHTML = TYPES.filter(([, k]) => k !== "cache_write" || data.windows.weekly.cache_write_tokens)
      .map(([c, , name]) => `<span><i class="key ${c}"></i>${name}</span>`).join("");
    const unpriced = data.meta.unpriced_models;
    $("costSide").innerHTML = `<h2>At API list prices</h2>
      <div class="mid">${usd(s.total_cost)}</div>
      <p>${usd(s.uncached_equivalent_cost)} without the cache</p>
      <p class="muted">${fmt(s.total_tokens)} tokens, ${pct(s.cache_hit_rate)} of input from cache</p>
      <p class="muted">${plural(s.range_prompts, "prompt")}, ${plural(s.range_steps, "step")}, ${plural(s.range_sessions, "session")}</p>
      ${unpriced.length ? `<p class="warn">No price for ${unpriced.map(esc).join(", ")}, so not counted.</p>` : ""}`;
    const rows = data.timeline;
    $("timelineTitle").textContent = data.meta.range === "5h" || data.meta.range === "24h" ? "Per hour" : "Per day";
    if (!rows.length) { $("timelineChart").innerHTML = `<p class="empty">Nothing in this range.</p>`; return; }
    stackedBars($("timelineChart"), rows, 200, 3, {
      cost: timelineMode === "cost",
      name: `${timelineMode === "cost" ? "Cost" : "Tokens"} over time`,
      labels: (f, slot) => {
        const every = Math.ceil(58 / slot);
        return rows.map((r, i) => (rows.length - 1 - i) % every ? "" : `<text x="${PAD.l + (i + 0.5) * slot}" y="${f.height - 4}" text-anchor="middle">${esc(r.label)}</text>`).join("");
      },
      tip: (r) => tipRows(r.key, [["Cost", usd(r.cost)], ["Tokens", fmt(r.total_tokens)], ...typeRows(r), ["Steps", r.steps]]),
    });
  }

  // Columns are [heading, cell(row), class]. "opt" columns are dropped on phones.
  function table(id, cols, rows, attrs = () => "") {
    if (!rows.length) { $(id).innerHTML = `<p class="empty">Nothing in this range.</p>`; return; }
    $(id).innerHTML = `<table><thead><tr>${cols.map(([h, , c]) => `<th class="${c.replace("name", "").replace("bar", "")}">${h}</th>`).join("")}</tr></thead><tbody>${
      rows.map((r) => `<tr ${attrs(r)}>${cols.map(([, cell, c]) => `<td class="${c}">${cell(r)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  }

  function renderTables() {
    const s = data.summary, hasWrite = s.cache_write_tokens > 0;
    table("types", [
      ["Type", (t) => `<span class="key ${TYPES.find((x) => x[1] === t.type)[0]}"></span>${esc(t.label)}`, "name"],
      ["", (t) => `<div class="stack"><i class="${TYPES.find((x) => x[1] === t.type)[0]}" style="width:${t.cost_share}%"></i></div>`, "bar opt"],
      ["Cost", (t) => usd(t.cost), "n"],
      ["of cost", (t) => pct(t.cost_share), "n"],
      ["Tokens", (t) => fmt(t.tokens), "n"],
      ["of tokens", (t) => pct(t.token_share), "n opt"],
      ["Per 1M", (t) => usd(t.effective_per_1m), "n opt"],
    ], data.token_types.filter((t) => t.type !== "cache_write" || hasWrite));

    const top = Math.max(0.0001, ...data.models.map((m) => m.total_cost));
    table("models", [
      ["Model", (m) => `<span title="${esc(m.id)}, ${fmt(m.context_limit)} context">${esc(m.label)}</span>`, "name"],
      ["", (m) => `<div class="stack">${TYPES.map(([c, k]) => `<i class="${c}" style="width:${m[k + "_cost"] / top * 100}%"></i>`).join("")}</div>`, "bar"],
      ["Cost", (m) => m.priced ? usd(m.total_cost) : "no price", "n"],
      ["Tokens", (m) => fmt(m.total_tokens), "n"],
      ["Input", (m) => fmt(m.input_tokens), "n opt"],
      ["Cache read", (m) => fmt(m.cache_read_tokens), "n opt"],
      ...(hasWrite ? [["Cache write", (m) => fmt(m.cache_write_tokens), "n opt"]] : []),
      ["Output", (m) => fmt(m.output_tokens), "n opt"],
      ["Cached", (m) => pct(m.cache_hit_rate), "n opt"],
      ["Steps", (m) => m.steps.toLocaleString("en-US"), "n opt"],
    ], data.models);

    table("workspaces", [
      ["Workspace", (w) => `<span title="${esc(w.name)}">${esc(w.name)}</span>`, "name"],
      ["Cost", (w) => usd(w.cost), "n"],
      ["of cost", (w) => pct(w.cost_share), "n opt"],
      ["Tokens", (w) => fmt(w.total_tokens), "n"],
      ["Cached", (w) => pct(w.cache_hit_rate), "n opt"],
      ["Sessions", (w) => w.sessions, "n"],
    ], data.workspaces.slice(0, 8));

    const focused = document.activeElement?.dataset?.cid;
    const shown = currentConv();
    table("sessions", [
      ["Session", (c) => `<button type="button" data-cid="${esc(c.id)}" title="${esc(c.title)}">${esc(c.title)}</button>`, "name"],
      ["Workspace", (c) => esc(c.workspace), "opt"],
      ["Model", (c) => esc(c.model_label), "opt"],
      ["Last step", (c) => c.is_live ? "active" : ago(c.last_activity), "n"],
      ["Context", (c) => `<span class="${level(c.current_pct)}">${pct(c.current_pct)}</span>`, "n"],
      ["Compactions", (c) => c.compactions, "n opt"],
      ["Cost", (c) => usd(c.cost), "n"],
    ], data.conversations.slice(0, 10), (c) => c === shown ? 'aria-current="true"' : "");
    $("sessions").querySelectorAll("[data-cid]").forEach((b) => {
      if (b.dataset.cid === focused) b.focus({ preventScroll: true });
      b.addEventListener("click", () => {
        pickedConv = b.dataset.cid;
        render();
        $("context").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
      });
    });
  }

  function renderStatus() {
    const el = $("status");
    const at = data ? new Date(data.meta.scanned_at) : null;
    el.className = unreachable ? "crit" : "";
    el.disabled = !LIVE_MODE;
    el.title = LIVE_MODE ? (autoRefresh ? "Pause refreshing" : "Resume refreshing") : "";
    if (!LIVE_MODE) el.textContent = `Snapshot from ${at.toLocaleString()}`;
    else if (unreachable) el.textContent = at ? `Server not responding. Showing ${at.toLocaleTimeString()}` : "Server not responding";
    else if (!at) el.textContent = "Loading";
    else el.textContent = autoRefresh ? `Updated ${at.toLocaleTimeString()}, every ${data.config.refresh_seconds}s` : `Paused at ${at.toLocaleTimeString()}`;
  }

  function press(id, value) {
    $(id).querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === value)));
  }
  function render() {
    renderStatus();
    if (!data) return;
    const w = data.windows;
    $("tip").style.visibility = "hidden";
    renderContext();
    // The rate covers the last hour when there was activity in it, otherwise the whole window.
    const lately = w.five_hour.buckets.slice(-6).some((b) => b.total_tokens);
    renderWindow("fiveHour", "Last 5 hours", w.five_hour, w.five_hour.burn_tok_per_min, lately ? "a minute in the last hour" : "a minute");
    renderWindow("week", "Last 7 days", w.weekly, w.weekly.avg_tok_per_day, "a day");
    renderCost();
    renderTables();
  }

  async function load() {
    if (!LIVE_MODE) {
      data = EMBEDDED_DATA[range] || Object.values(EMBEDDED_DATA)[0];
      render();
      return;
    }
    const asked = range;
    try {
      const res = await fetch(`/api/data?range=${encodeURIComponent(asked)}`, { cache: "no-store" });
      if (!res.ok) throw new Error("HTTP " + res.status);
      const next = await res.json();
      if (asked !== range) return;   // a newer range was picked while this was loading
      data = next;
      unreachable = false;
    } catch (err) {
      unreachable = true;
      renderStatus();
      return;
    }
    render();
  }
  function schedule() {
    clearInterval(timer);
    if (LIVE_MODE && autoRefresh) timer = setInterval(load, Math.max(2, data?.config.refresh_seconds || 5) * 1000);
  }

  function choice(id, set) {
    $(id).addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      set(b.dataset.v);
      press(id, b.dataset.v);
    });
  }
  choice("rangeChoice", (v) => { range = v; load(); });
  choice("scaleChoice", (v) => { scale = v; if (data) renderContext(); });
  choice("timelineChoice", (v) => { timelineMode = v; if (data) renderCost(); });
  $("convSelect").addEventListener("change", (e) => { pickedConv = e.target.value; render(); });
  $("refreshBtn").addEventListener("click", load);
  $("status").addEventListener("click", () => { autoRefresh = !autoRefresh; renderStatus(); schedule(); });
  $("exportBtn").addEventListener("click", () => {
    if (!data) return;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    a.download = `antigravity-usage-${range}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  });

  function setTheme(t) {
    document.documentElement.dataset.theme = t;
    $("themeBtn").textContent = t === "light" ? "Dark" : "Light";
  }
  setTheme(localStorage.getItem("ag_usage_theme") === "light" ? "light" : "dark");
  $("themeBtn").addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    localStorage.setItem("ag_usage_theme", next);
    setTheme(next);
  });

  $("settingsBtn").addEventListener("click", () => {
    if (!data) return;
    $("inpWarn").value = data.config.context_warn_pct;
    $("inpCrit").value = data.config.context_critical_pct;
    $("inpRefresh").value = data.config.refresh_seconds;
    $("settings").showModal();
  });
  $("cancelSettings").addEventListener("click", () => $("settings").close());
  $("saveSettings").addEventListener("click", async () => {
    const cfg = {
      context_warn_pct: Number($("inpWarn").value) || 70,
      context_critical_pct: Number($("inpCrit").value) || 85,
      refresh_seconds: Math.max(2, Number($("inpRefresh").value) || 5),
    };
    $("settings").close();
    if (!LIVE_MODE) {
      Object.values(EMBEDDED_DATA).forEach((d) => Object.assign(d.config, cfg));
      render();
      return;
    }
    try {
      await fetch("/api/config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cfg) });
    } catch (err) { /* load() reports the lost server */ }
    await load();
    schedule();
  });

  let width = innerWidth;
  addEventListener("resize", () => { if (innerWidth !== width) { width = innerWidth; render(); } });
  press("rangeChoice", range);
  load().then(schedule);
})();
</script>
</body>
</html>
"""
