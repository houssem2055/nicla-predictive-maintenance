#!/usr/bin/env python3
"""
Industry 4.0 Predictive Maintenance - Pro SCADA/IIoT Web Dashboard
------------------------------------------------------------------
Serves a professional real-time IIoT UI on http://127.0.0.1:8050 with:
- Live USB Serial (Arduino Nicla Voice) & Simulation modes
- Dynamic COM port discovery & switching (/api/ports, /api/port)
- Animated SVG radial gauge, interactive trend chart, class breakdown
- CSV export (/api/export.csv) and event filtering
"""

import argparse
import csv
import json
import os
import random
import threading
import time
from collections import deque
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

try:
    import serial
    import serial.tools.list_ports
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(BASE_DIR, "pdm_events.csv")

STATE_LOCK = threading.Lock()
EVENT_HISTORY = deque(maxlen=80)
RUNTIME_STATE = {
    "mode": "serial",
    "port": "COM7",
    "baud": 115200,
    "connected": False,
    "device": "Nicla_Motor_01",
    "status": "WAITING",
    "label": "Standby",
    "severity": "ok",
    "score": 0.0,
    "last_raw": "",
    "last_update": "--:--:--",
    "error": "",
    "counts": {"ok": 0, "warn": 0, "fault": 0},
    "class_counts": {
        "Normal": 0,
        "Inner_Race_Fault": 0,
        "Ball_Fault": 0,
        "Outer_Race_Fault": 0,
    },
    "force_reconnect": False,
}


def append_csv(ts: str, device: str, status: str, score: float) -> None:
    exists = os.path.exists(LOG_FILE)
    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if not exists:
            w.writerow(["timestamp", "device", "status", "score"])
        w.writerow([ts, device, status, f"{score:.2f}"])


def record_event(status_text: str, score: float, raw_line: str = "") -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    full_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if status_text.startswith("FAULT"):
        severity = "fault"
    elif status_text.startswith("WARN"):
        severity = "warn"
    else:
        severity = "ok"

    label = status_text.split(":", 1)[1] if ":" in status_text else status_text

    with STATE_LOCK:
        RUNTIME_STATE["status"] = status_text
        RUNTIME_STATE["label"] = label
        RUNTIME_STATE["severity"] = severity
        RUNTIME_STATE["score"] = round(score, 3)
        RUNTIME_STATE["last_raw"] = raw_line
        RUNTIME_STATE["last_update"] = ts
        RUNTIME_STATE["counts"][severity] += 1
        if label in RUNTIME_STATE["class_counts"]:
            RUNTIME_STATE["class_counts"][label] += 1
        EVENT_HISTORY.append(
            {
                "ts": ts,
                "status": status_text,
                "label": label,
                "severity": severity,
                "score": round(score, 3),
            }
        )
    append_csv(full_ts, RUNTIME_STATE["device"], status_text, score)


def parse_pdm_line(line: str) -> None:
    line = line.strip()
    if not line:
        return
    with STATE_LOCK:
        RUNTIME_STATE["last_raw"] = line

    clean = line.replace("[PDM]", "").strip()
    if "|" in clean and (
        clean.startswith("OK:") or clean.startswith("WARN:") or clean.startswith("FAULT:")
    ):
        state_part, score_part = clean.split("|", 1)
        try:
            score = float(score_part)
        except ValueError:
            score = 0.0
        record_event(state_part.strip(), score, line)
    elif "Error opening:" in line or "ERR:" in line:
        with STATE_LOCK:
            RUNTIME_STATE["error"] = line


def serial_worker() -> None:
    sim_idx = 0
    sim_samples = [
        ("OK:Normal", 0.06),
        ("OK:Normal", 0.08),
        ("OK:Normal", 0.05),
        ("WARN:Inner_Race_Fault", 0.68),
        ("OK:Normal", 0.09),
        ("WARN:Outer_Race_Fault", 0.74),
        ("WARN:Outer_Race_Fault", 0.79),
        ("FAULT:Outer_Race_Fault", 0.86),
        ("OK:Normal", 0.07),
        ("WARN:Ball_Fault", 0.71),
        ("OK:Normal", 0.05),
    ]

    ser = None
    while True:
        with STATE_LOCK:
            mode = RUNTIME_STATE["mode"]
            port = RUNTIME_STATE["port"]
            baud = RUNTIME_STATE["baud"]
            reconnect = RUNTIME_STATE["force_reconnect"]
            if reconnect:
                RUNTIME_STATE["force_reconnect"] = False

        if reconnect and ser is not None:
            try:
                ser.close()
            except Exception:
                pass
            ser = None

        if mode == "simulate":
            if ser is not None:
                try:
                    ser.close()
                except Exception:
                    pass
                ser = None
            with STATE_LOCK:
                RUNTIME_STATE["connected"] = True
                RUNTIME_STATE["error"] = ""
            st, sc = sim_samples[sim_idx % len(sim_samples)]
            sim_idx += 1
            record_event(st, max(0.0, sc + random.uniform(-0.02, 0.02)), f"[SIM] {st}|{sc:.2f}")
            time.sleep(1.0)
            continue

        if not HAS_SERIAL:
            with STATE_LOCK:
                RUNTIME_STATE["connected"] = False
                RUNTIME_STATE["error"] = "pyserial is not installed"
            time.sleep(2.0)
            continue

        if ser is None or not ser.is_open:
            try:
                ser = serial.Serial(port, baud, timeout=1.0)
                ser.dtr = True
                with STATE_LOCK:
                    RUNTIME_STATE["connected"] = True
                    RUNTIME_STATE["error"] = ""
            except Exception as exc:
                with STATE_LOCK:
                    RUNTIME_STATE["connected"] = False
                    RUNTIME_STATE["error"] = f"Port {port} unavailable: {exc}"
                time.sleep(2.0)
                continue

        try:
            raw = ser.readline().decode("utf-8", errors="ignore")
            if raw:
                parse_pdm_line(raw)
        except Exception as exc:
            with STATE_LOCK:
                RUNTIME_STATE["connected"] = False
                RUNTIME_STATE["error"] = str(exc)
            try:
                ser.close()
            except Exception:
                pass
            ser = None
            time.sleep(1.5)


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Industry 4.0 Predictive Maintenance — Nicla Voice</title>
  <style>
    :root {
      --bg: #070b14;
      --surface: #0f172a;
      --surface-2: #162033;
      --border: rgba(148, 163, 184, 0.14);
      --text: #f8fafc;
      --muted: #94a3b8;
      --ok: #10b981;
      --warn: #f59e0b;
      --fault: #ef4444;
      --accent: #38bdf8;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: radial-gradient(circle at top right, #0f1d38 0%, var(--bg) 55%);
      color: var(--text);
      font-family: 'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif;
      min-height: 100vh;
    }
    .shell { max-width: 1280px; margin: 0 auto; padding: 20px 24px 40px; }

    /* Topbar */
    .topbar {
      display: flex; justify-content: space-between; align-items: center;
      flex-wrap: wrap; gap: 14px;
      background: rgba(15, 23, 42, 0.85);
      backdrop-filter: blur(10px);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 14px 20px;
      margin-bottom: 20px;
    }
    .brand { display: flex; align-items: center; gap: 14px; }
    .brand-icon {
      width: 42px; height: 42px; border-radius: 12px;
      background: linear-gradient(135deg, #0284c7, #2563eb);
      display: grid; place-items: center; font-weight: 800; font-size: 1.05rem;
      box-shadow: 0 6px 20px rgba(37, 99, 235, 0.35);
    }
    .brand h1 { margin: 0; font-size: 1.18rem; letter-spacing: -0.01em; }
    .brand-sub { color: var(--muted); font-size: 0.82rem; margin-top: 2px; }

    .toolbar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
    .pill {
      display: inline-flex; align-items: center; gap: 7px;
      padding: 7px 12px; border-radius: 999px; font-size: 0.82rem; font-weight: 600;
      background: var(--surface-2); border: 1px solid var(--border);
    }
    .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--ok); }
    .dot.off { background: var(--fault); }
    .dot.live { animation: blink 1.4s infinite; }
    @keyframes blink { 0%,100% { opacity: 1; } 50% { opacity: 0.35; } }

    select, button {
      background: var(--surface-2); color: var(--text);
      border: 1px solid var(--border); border-radius: 10px;
      padding: 8px 13px; font-size: 0.84rem; font-weight: 600;
      cursor: pointer; transition: all 0.15s ease;
    }
    button:hover, select:hover { border-color: rgba(56, 189, 248, 0.5); }
    button.active {
      background: rgba(56, 189, 248, 0.14);
      border-color: var(--accent); color: var(--accent);
    }
    button.ghost { background: transparent; }

    /* Hero Health Banner */
    .hero {
      display: grid; grid-template-columns: 1.3fr 1fr; gap: 16px; margin-bottom: 18px;
    }
    @media (max-width: 900px) { .hero { grid-template-columns: 1fr; } }

    .card {
      background: rgba(15, 23, 42, 0.88);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 18px 20px;
      box-shadow: 0 10px 30px rgba(0, 0, 0, 0.22);
    }
    .card-label {
      color: var(--muted); font-size: 0.78rem; text-transform: uppercase;
      letter-spacing: 0.06em; font-weight: 600; margin-bottom: 10px;
      display: flex; justify-content: space-between; align-items: center;
    }

    .health-row { display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
    .status-pill {
      display: inline-flex; align-items: center; gap: 8px;
      padding: 8px 16px; border-radius: 999px; font-weight: 700; font-size: 1.05rem;
    }
    .sev-ok { background: rgba(16,185,129,0.14); color: var(--ok); border: 1px solid rgba(16,185,129,0.45); }
    .sev-warn { background: rgba(245,158,11,0.14); color: var(--warn); border: 1px solid rgba(245,158,11,0.5); }
    .sev-fault { background: rgba(239,68,68,0.18); color: var(--fault); border: 1px solid rgba(239,68,68,0.65); animation: pulse 1.1s infinite; }
    @keyframes pulse { 0%,100% { box-shadow: 0 0 0 0 rgba(239,68,68,0.35); } 50% { box-shadow: 0 0 0 10px rgba(239,68,68,0); } }

    .advice { color: var(--muted); font-size: 0.9rem; margin-top: 12px; line-height: 1.45; }
    .meta-strip {
      display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 16px;
      padding-top: 14px; border-top: 1px solid var(--border);
    }
    .meta-k { color: var(--muted); font-size: 0.75rem; }
    .meta-v { font-size: 1.05rem; font-weight: 700; margin-top: 2px; }

    /* Gauge */
    .gauge-wrap { display: flex; flex-direction: column; align-items: center; justify-content: center; }
    .gauge-svg { width: 220px; height: 125px; overflow: visible; }
    .gauge-score { font-size: 2rem; font-weight: 800; margin-top: -12px; }

    /* Class Breakdown */
    .classes-grid {
      display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 18px;
    }
    @media (max-width: 820px) { .classes-grid { grid-template-columns: repeat(2, 1fr); } }
    .cls-card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 14px; padding: 14px 16px; transition: all 0.2s ease;
    }
    .cls-card.active-ok { border-color: var(--ok); background: rgba(16,185,129,0.08); }
    .cls-card.active-warn { border-color: var(--warn); background: rgba(245,158,11,0.08); }
    .cls-card.active-fault { border-color: var(--fault); background: rgba(239,68,68,0.1); }
    .cls-name { font-size: 0.86rem; font-weight: 600; color: var(--muted); }
    .cls-count { font-size: 1.45rem; font-weight: 800; margin-top: 6px; }

    /* Chart + Table */
    .main-grid { display: grid; grid-template-columns: 1.35fr 1fr; gap: 16px; }
    @media (max-width: 960px) { .main-grid { grid-template-columns: 1fr; } }
    canvas { width: 100%; height: 260px; display: block; border-radius: 10px; background: #090f1d; }

    .table-wrap { max-height: 260px; overflow-y: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 0.84rem; }
    th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); }
    th { color: var(--muted); font-weight: 600; position: sticky; top: 0; background: var(--surface); }

    .raw-bar {
      margin-top: 16px; padding: 10px 14px; border-radius: 10px;
      background: #060a13; border: 1px solid var(--border);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.82rem;
      display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap;
    }
    .err-text { color: #fca5a5; }
  </style>
</head>
<body>
<div class="shell">
  <div class="topbar">
    <div class="brand">
      <div class="brand-icon">4.0</div>
      <div>
        <h1>Predictive Maintenance Command Center</h1>
        <div class="brand-sub">Arduino Pro Nicla Voice (BMI270 + Edge Impulse) &bull; Real-Time Edge Diagnostics</div>
      </div>
    </div>
    <div class="toolbar">
      <div class="pill">
        <span id="connDot" class="dot off"></span>
        <span id="connText">Disconnected</span>
      </div>
      <select id="portSelect" onchange="changePort(this.value)" title="Select COM Port"></select>
      <button id="btnSerial" onclick="setMode('serial')">USB Serial</button>
      <button id="btnSim" onclick="setMode('simulate')">Simulation</button>
      <button class="ghost" onclick="window.location='/api/export.csv'">Export CSV</button>
      <button class="ghost" onclick="clearEvents()">Clear</button>
    </div>
  </div>

  <div class="hero">
    <div class="card">
      <div class="card-label">
        <span>Machine Health Overview</span>
        <span>Device: <b id="devName" style="color:var(--text)">Nicla_Motor_01</b></span>
      </div>
      <div class="health-row">
        <div>
          <div style="font-size:0.85rem;color:var(--muted);margin-bottom:4px;">Detected Condition</div>
          <div id="labelVal" style="font-size:2rem;font-weight:800;letter-spacing:-0.02em;">Standby</div>
        </div>
        <div id="statusBadge" class="status-pill sev-ok">WAITING</div>
      </div>
      <div id="adviceBox" class="advice">Waiting for edge inference frames from Arduino Nicla Voice...</div>
      <div class="meta-strip">
        <div><div class="meta-k">Normal Events</div><div class="meta-v" style="color:var(--ok)" id="cOk">0</div></div>
        <div><div class="meta-k">Warnings</div><div class="meta-v" style="color:var(--warn)" id="cWarn">0</div></div>
        <div><div class="meta-k">Critical Faults</div><div class="meta-v" style="color:var(--fault)" id="cFault">0</div></div>
      </div>
    </div>

    <div class="card gauge-wrap">
      <div class="card-label" style="width:100%;">
        <span>Anomaly / Confidence Gauge</span>
        <span id="lastTime">--:--:--</span>
      </div>
      <svg class="gauge-svg" viewBox="0 0 220 120">
        <path d="M 20 105 A 90 90 0 0 1 200 105" fill="none" stroke="#1e293b" stroke-width="16" stroke-linecap="round"/>
        <path id="gaugeArc" d="M 20 105 A 90 90 0 0 1 200 105" fill="none" stroke="#10b981" stroke-width="16"
              stroke-linecap="round" stroke-dasharray="283" stroke-dashoffset="283" style="transition:stroke-dashoffset 0.4s ease, stroke 0.3s ease;"/>
      </svg>
      <div id="scoreVal" class="gauge-score">0.00</div>
      <div style="color:var(--muted);font-size:0.8rem;margin-top:2px;">Threshold: 0.60 (3 consecutive windows = FAULT)</div>
    </div>
  </div>

  <div class="classes-grid">
    <div class="cls-card" id="card-Normal">
      <div class="cls-name">Normal (Healthy)</div>
      <div class="cls-count" id="cnt-Normal">0</div>
    </div>
    <div class="cls-card" id="card-Inner_Race_Fault">
      <div class="cls-name">Inner Race Fault</div>
      <div class="cls-count" id="cnt-Inner_Race_Fault">0</div>
    </div>
    <div class="cls-card" id="card-Ball_Fault">
      <div class="cls-name">Ball Fault</div>
      <div class="cls-count" id="cnt-Ball_Fault">0</div>
    </div>
    <div class="cls-card" id="card-Outer_Race_Fault">
      <div class="cls-name">Outer Race Fault</div>
      <div class="cls-count" id="cnt-Outer_Race_Fault">0</div>
    </div>
  </div>

  <div class="main-grid">
    <div class="card">
      <div class="card-label">
        <span>Real-Time Score Trend</span>
        <span style="color:var(--accent)">800 Hz &bull; 500 ms Windows</span>
      </div>
      <canvas id="chart" width="760" height="260"></canvas>
    </div>

    <div class="card">
      <div class="card-label">
        <span>Event Stream</span>
        <select id="sevFilter" onchange="refresh()" style="padding:4px 8px;font-size:0.75rem;">
          <option value="all">All Events</option>
          <option value="warn">Warnings Only</option>
          <option value="fault">Faults Only</option>
        </select>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Time</th><th>Status</th><th>Class</th><th>Score</th></tr></thead>
          <tbody id="logBody"></tbody>
        </table>
      </div>
    </div>
  </div>

  <div class="raw-bar">
    <span>Serial Stream: <code id="rawLine" style="color:#93c5fd;">--</code></span>
    <span id="errBox" class="err-text"></span>
  </div>
</div>

<script>
const ADVICE = {
  ok: 'Equipment operating within normal vibration bounds. No maintenance action required.',
  warn: 'Elevated vibration signature detected. Monitoring consecutive windows for confirmation.',
  fault: 'CRITICAL: Persistent bearing fault confirmed across 3 consecutive windows. Schedule inspection!'
};

async function loadPorts() {
  try {
    const res = await fetch('/api/ports');
    const data = await res.json();
    const sel = document.getElementById('portSelect');
    const cur = data.current;
    const ports = data.ports.length ? data.ports : [cur];
    sel.innerHTML = ports.map(p => `<option value="${p}" ${p===cur?'selected':''}>${p}</option>`).join('');
  } catch (e) {}
}

async function changePort(port) {
  await fetch('/api/port?port=' + encodeURIComponent(port), { method: 'POST' });
  refresh();
}

async function setMode(mode) {
  await fetch('/api/mode?mode=' + mode, { method: 'POST' });
  refresh();
}

async function clearEvents() {
  await fetch('/api/clear', { method: 'POST' });
  refresh();
}

function updateGauge(score, severity) {
  const arc = document.getElementById('gaugeArc');
  const clamped = Math.max(0, Math.min(1, score));
  const totalLen = 283;
  arc.style.strokeDashoffset = (totalLen * (1 - clamped)).toFixed(1);
  arc.style.stroke = severity === 'fault' ? '#ef4444' : (severity === 'warn' ? '#f59e0b' : '#10b981');
}

function drawChart(history) {
  const c = document.getElementById('chart');
  const ctx = c.getContext('2d');
  ctx.clearRect(0, 0, c.width, c.height);

  const pad = 32, w = c.width - pad * 2, h = c.height - pad * 2;
  ctx.strokeStyle = 'rgba(148,163,184,0.12)';
  ctx.lineWidth = 1;
  ctx.fillStyle = '#64748b';
  ctx.font = '11px Segoe UI, sans-serif';

  for (let i = 0; i <= 4; i++) {
    const y = pad + (h * i / 4);
    ctx.beginPath(); ctx.moveTo(pad, y); ctx.lineTo(pad + w, y); ctx.stroke();
    ctx.fillText((1 - i * 0.25).toFixed(2), 4, y + 4);
  }

  // Threshold dashed line at 0.60
  const yThresh = pad + h * (1 - 0.60);
  ctx.save();
  ctx.setLineDash([5, 5]);
  ctx.strokeStyle = 'rgba(245, 158, 11, 0.5)';
  ctx.beginPath(); ctx.moveTo(pad, yThresh); ctx.lineTo(pad + w, yThresh); ctx.stroke();
  ctx.restore();

  if (!history.length) return;
  const maxVal = Math.max(1.0, ...history.map(x => x.score));

  const grad = ctx.createLinearGradient(0, pad, 0, pad + h);
  grad.addColorStop(0, 'rgba(56, 189, 248, 0.30)');
  grad.addColorStop(1, 'rgba(56, 189, 248, 0.0)');

  ctx.beginPath();
  history.forEach((pt, idx) => {
    const x = pad + (history.length === 1 ? w / 2 : (idx / (history.length - 1)) * w);
    const y = pad + h - (pt.score / maxVal) * h;
    if (idx === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  });
  ctx.strokeStyle = '#38bdf8';
  ctx.lineWidth = 2.5;
  ctx.stroke();

  ctx.lineTo(pad + (history.length === 1 ? w / 2 : w), pad + h);
  ctx.lineTo(pad + (history.length === 1 ? w / 2 : 0), pad + h);
  ctx.closePath();
  ctx.fillStyle = grad;
  ctx.fill();

  history.forEach((pt, idx) => {
    const x = pad + (history.length === 1 ? w / 2 : (idx / (history.length - 1)) * w);
    const y = pad + h - (pt.score / maxVal) * h;
    ctx.fillStyle = pt.severity === 'fault' ? '#ef4444' : (pt.severity === 'warn' ? '#f59e0b' : '#10b981');
    ctx.beginPath(); ctx.arc(x, y, 3.8, 0, Math.PI * 2); ctx.fill();
  });
}

async function refresh() {
  try {
    const res = await fetch('/api/status');
    const data = await res.json();
    const s = data.state;

    document.getElementById('btnSerial').className = s.mode === 'serial' ? 'active' : '';
    document.getElementById('btnSim').className = s.mode === 'simulate' ? 'active' : '';

    const dot = document.getElementById('connDot');
    dot.className = s.connected ? 'dot live' : 'dot off';
    document.getElementById('connText').textContent = s.connected
      ? (s.mode === 'simulate' ? 'Simulation Active' : `Live (${s.port})`)
      : 'Disconnected';

    const badge = document.getElementById('statusBadge');
    badge.textContent = s.status;
    badge.className = 'status-pill sev-' + s.severity;

    document.getElementById('devName').textContent = s.device;
    document.getElementById('labelVal').textContent = s.label;
    document.getElementById('scoreVal').textContent = Number(s.score).toFixed(2);
    document.getElementById('lastTime').textContent = s.last_update;
    document.getElementById('adviceBox').textContent = ADVICE[s.severity] || ADVICE.ok;
    document.getElementById('errBox').textContent = s.error || '';
    document.getElementById('rawLine').textContent = s.last_raw || '--';

    document.getElementById('cOk').textContent = s.counts.ok;
    document.getElementById('cWarn').textContent = s.counts.warn;
    document.getElementById('cFault').textContent = s.counts.fault;

    updateGauge(Number(s.score), s.severity);

    ['Normal', 'Inner_Race_Fault', 'Ball_Fault', 'Outer_Race_Fault'].forEach(cls => {
      document.getElementById('cnt-' + cls).textContent = s.class_counts[cls] || 0;
      const el = document.getElementById('card-' + cls);
      el.className = 'cls-card' + (s.label === cls ? (' active-' + s.severity) : '');
    });

    drawChart(data.history);

    const filter = document.getElementById('sevFilter').value;
    const rows = data.history.filter(e => filter === 'all' || e.severity === filter);
    document.getElementById('logBody').innerHTML = rows.slice(-20).reverse().map(e =>
      `<tr><td>${e.ts}</td><td><span class="status-pill sev-${e.severity}" style="padding:2px 8px;font-size:0.74rem;">${e.status}</span></td><td>${e.label}</td><td>${e.score.toFixed(2)}</td></tr>`
    ).join('');
  } catch (e) {}
}

loadPorts();
setInterval(refresh, 1000);
refresh();
</script>
</body>
</html>
"""


class DashboardHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/status":
            with STATE_LOCK:
                payload = {
                    "state": {
                        **RUNTIME_STATE,
                        "counts": dict(RUNTIME_STATE["counts"]),
                        "class_counts": dict(RUNTIME_STATE["class_counts"]),
                    },
                    "history": list(EVENT_HISTORY),
                }
            body = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif parsed.path == "/api/ports":
            ports = [p.device for p in serial.tools.list_ports.comports()] if HAS_SERIAL else []
            with STATE_LOCK:
                cur = RUNTIME_STATE["port"]
            body = json.dumps({"ports": ports, "current": cur}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)
        elif parsed.path == "/api/export.csv":
            if os.path.exists(LOG_FILE):
                with open(LOG_FILE, "rb") as f:
                    body = f.read()
            else:
                body = b"timestamp,device,status,score\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/csv")
            self.send_header("Content-Disposition", "attachment; filename=pdm_events.csv")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    def do_POST(self):
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        if parsed.path == "/api/mode":
            mode = "simulate" if qs.get("mode", ["serial"])[0] == "simulate" else "serial"
            with STATE_LOCK:
                RUNTIME_STATE["mode"] = mode
                RUNTIME_STATE["error"] = ""
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"ok":true}')
        elif parsed.path == "/api/port":
            port = qs.get("port", ["COM7"])[0]
            with STATE_LOCK:
                RUNTIME_STATE["port"] = port
                RUNTIME_STATE["force_reconnect"] = True
                RUNTIME_STATE["error"] = ""
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"ok":true}')
        elif parsed.path == "/api/clear":
            with STATE_LOCK:
                EVENT_HISTORY.clear()
                RUNTIME_STATE["counts"] = {"ok": 0, "warn": 0, "fault": 0}
                for k in RUNTIME_STATE["class_counts"]:
                    RUNTIME_STATE["class_counts"][k] = 0
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"ok":true}')


def main():
    parser = argparse.ArgumentParser(description="Nicla Voice Web Dashboard")
    parser.add_argument("--port", default="COM7", help="Serial COM port")
    parser.add_argument("--http-port", type=int, default=8050, help="Web UI port")
    parser.add_argument("--simulate", action="store_true", help="Start in simulation mode")
    args = parser.parse_args()

    with STATE_LOCK:
        RUNTIME_STATE["port"] = args.port
        RUNTIME_STATE["mode"] = "simulate" if args.simulate else "serial"

    t = threading.Thread(target=serial_worker, daemon=True)
    t.start()

    server = ThreadingHTTPServer(("127.0.0.1", args.http_port), DashboardHandler)
    print(f"Dashboard running at http://127.0.0.1:{args.http_port} (Serial={args.port})")
    server.serve_forever()


if __name__ == "__main__":
    main()
