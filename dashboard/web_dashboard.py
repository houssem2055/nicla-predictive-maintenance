#!/usr/bin/env python3
"""
Industry 4.0 Predictive Maintenance - Live Web Dashboard
--------------------------------------------------------
Serves a real-time SCADA/IIoT Web UI on http://localhost:8050 that reads
live [PDM] STATE|SCORE messages from Arduino Nicla Voice over USB Serial (e.g. COM7),
or runs in Simulation mode when no hardware is attached, and logs events to CSV.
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
from urllib.parse import urlparse

try:
    import serial
    import serial.tools.list_ports
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(BASE_DIR, "pdm_events.csv")

STATE_LOCK = threading.Lock()
EVENT_HISTORY = deque(maxlen=60)
RUNTIME_STATE = {
    "mode": "serial",
    "port": "COM7",
    "baud": 115200,
    "connected": False,
    "device": "Nicla_Motor_01",
    "status": "WAITING",
    "label": "Booting...",
    "severity": "ok",
    "score": 0.0,
    "last_raw": "",
    "last_update": "--:--:--",
    "error": "",
    "counts": {"ok": 0, "warn": 0, "fault": 0},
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

    # Expected format: "[PDM] OK:Normal|0.05" or "OK:Normal|0.05"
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
    ]

    ser = None
    while True:
        with STATE_LOCK:
            mode = RUNTIME_STATE["mode"]
            port = RUNTIME_STATE["port"]
            baud = RUNTIME_STATE["baud"]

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

        # Serial mode
        if not HAS_SERIAL:
            with STATE_LOCK:
                RUNTIME_STATE["connected"] = False
                RUNTIME_STATE["error"] = "pyserial not installed"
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
                    RUNTIME_STATE["error"] = f"Cannot open {port}: {exc}"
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
      --bg: #0b1120; --panel: #111827; --border: #1f2937;
      --text: #f3f4f6; --muted: #9ca3af;
      --ok: #10b981; --warn: #f59e0b; --fault: #ef4444; --accent: #38bdf8;
    }
    * { box-sizing: border-box; font-family: 'Segoe UI', system-ui, sans-serif; }
    body { margin: 0; background: var(--bg); color: var(--text); padding: 20px; }
    .container { max-width: 1120px; margin: 0 auto; }
    header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; margin-bottom: 20px; }
    h1 { margin: 0; font-size: 1.4rem; }
    .sub { color: var(--muted); font-size: 0.9rem; }
    .controls { display: flex; gap: 8px; align-items: center; }
    button, select { background: var(--panel); color: var(--text); border: 1px solid var(--border); padding: 8px 12px; border-radius: 8px; cursor: pointer; }
    button.active { border-color: var(--accent); color: var(--accent); }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; margin-bottom: 20px; }
    .card { background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 16px; }
    .card-title { color: var(--muted); font-size: 0.85rem; margin-bottom: 8px; }
    .big-val { font-size: 1.7rem; font-weight: 700; }
    .badge { display: inline-block; padding: 6px 14px; border-radius: 999px; font-weight: 700; font-size: 1rem; }
    .sev-ok { background: rgba(16,185,129,0.15); color: var(--ok); border: 1px solid var(--ok); }
    .sev-warn { background: rgba(245,158,11,0.15); color: var(--warn); border: 1px solid var(--warn); }
    .sev-fault { background: rgba(239,68,68,0.18); color: var(--fault); border: 1px solid var(--fault); animation: pulse 1s infinite; }
    @keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.6; } }
    canvas { width: 100%; height: 220px; background: #0f172a; border-radius: 8px; display: block; }
    table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
    th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }
    th { color: var(--muted); font-weight: 600; }
    .err { color: #fca5a5; font-size: 0.85rem; margin-top: 6px; }
  </style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <h1>Industry 4.0 Predictive Maintenance</h1>
      <div class="sub">Arduino Pro Nicla Voice (BMI270 + Edge Impulse) &bull; Real-Time Edge Monitor</div>
    </div>
    <div class="controls">
      <button id="btnSerial" onclick="setMode('serial')">USB Serial (<span id="portLbl">COM7</span>)</button>
      <button id="btnSim" onclick="setMode('simulate')">Simulation Mode</button>
    </div>
  </header>

  <div class="grid">
    <div class="card">
      <div class="card-title">Machine Health Status</div>
      <div id="statusBadge" class="badge sev-ok">WAITING</div>
      <div id="errBox" class="err"></div>
    </div>
    <div class="card">
      <div class="card-title">Detected Class</div>
      <div id="labelVal" class="big-val">--</div>
      <div class="sub">Last update: <span id="lastTime">--:--:--</span></div>
    </div>
    <div class="card">
      <div class="card-title">Anomaly / Confidence Score</div>
      <div id="scoreVal" class="big-val">0.00</div>
      <div class="sub">Connection: <span id="connState">Disconnected</span></div>
    </div>
    <div class="card">
      <div class="card-title">Event Counters</div>
      <div class="big-val" style="font-size:1.1rem;">
        <span style="color:var(--ok)">OK: <b id="cOk">0</b></span> &nbsp;|&nbsp;
        <span style="color:var(--warn)">WARN: <b id="cWarn">0</b></span> &nbsp;|&nbsp;
        <span style="color:var(--fault)">FAULT: <b id="cFault">0</b></span>
      </div>
      <div class="sub" style="margin-top:8px;">Raw: <code id="rawLine">--</code></div>
    </div>
  </div>

  <div class="card" style="margin-bottom:20px;">
    <div class="card-title">Real-Time Anomaly / Confidence Trend</div>
    <canvas id="chart" width="1040" height="220"></canvas>
  </div>

  <div class="card">
    <div class="card-title">Recent Edge Events (Logged to dashboard/pdm_events.csv)</div>
    <table>
      <thead><tr><th>Time</th><th>Status</th><th>Class</th><th>Score</th></tr></thead>
      <tbody id="logBody"></tbody>
    </table>
  </div>
</div>

<script>
async function setMode(mode) {
  await fetch('/api/mode?mode=' + mode, { method: 'POST' });
  refresh();
}

function drawChart(history) {
  const c = document.getElementById('chart');
  const ctx = c.getContext('2d');
  ctx.clearRect(0, 0, c.width, c.height);
  if (!history.length) return;

  const pad = 24, w = c.width - pad * 2, h = c.height - pad * 2;
  ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const y = pad + (h * i / 4);
    ctx.beginPath(); ctx.moveTo(pad, y); ctx.lineTo(pad + w, y); ctx.stroke();
  }

  const maxVal = Math.max(1.0, ...history.map(x => x.score));
  ctx.strokeStyle = '#38bdf8'; ctx.lineWidth = 2.5;
  ctx.beginPath();
  history.forEach((pt, idx) => {
    const x = pad + (history.length === 1 ? w / 2 : (idx / (history.length - 1)) * w);
    const y = pad + h - (pt.score / maxVal) * h;
    if (idx === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  });
  ctx.stroke();

  history.forEach((pt, idx) => {
    const x = pad + (history.length === 1 ? w / 2 : (idx / (history.length - 1)) * w);
    const y = pad + h - (pt.score / maxVal) * h;
    ctx.fillStyle = pt.severity === 'fault' ? '#ef4444' : (pt.severity === 'warn' ? '#f59e0b' : '#10b981');
    ctx.beginPath(); ctx.arc(x, y, 4, 0, Math.PI * 2); ctx.fill();
  });
}

async function refresh() {
  try {
    const res = await fetch('/api/status');
    const data = await res.json();
    const s = data.state;

    document.getElementById('portLbl').textContent = s.port;
    document.getElementById('btnSerial').className = s.mode === 'serial' ? 'active' : '';
    document.getElementById('btnSim').className = s.mode === 'simulate' ? 'active' : '';

    const badge = document.getElementById('statusBadge');
    badge.textContent = s.status;
    badge.className = 'badge sev-' + s.severity;

    document.getElementById('labelVal').textContent = s.label;
    document.getElementById('scoreVal').textContent = Number(s.score).toFixed(2);
    document.getElementById('lastTime').textContent = s.last_update;
    document.getElementById('connState').textContent = s.connected ? 'Connected' : 'Disconnected';
    document.getElementById('errBox').textContent = s.error || '';
    document.getElementById('rawLine').textContent = s.last_raw || '--';
    document.getElementById('cOk').textContent = s.counts.ok;
    document.getElementById('cWarn').textContent = s.counts.warn;
    document.getElementById('cFault').textContent = s.counts.fault;

    drawChart(data.history);

    const tbody = document.getElementById('logBody');
    tbody.innerHTML = data.history.slice(-10).reverse().map(e =>
      `<tr><td>${e.ts}</td><td><span class="badge sev-${e.severity}" style="padding:2px 8px;font-size:0.8rem;">${e.status}</span></td><td>${e.label}</td><td>${e.score.toFixed(2)}</td></tr>`
    ).join('');
  } catch (e) {}
}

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
                payload = {"state": dict(RUNTIME_STATE), "history": list(EVENT_HISTORY)}
            body = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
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
        if parsed.path == "/api/mode":
            mode = "simulate" if "mode=simulate" in parsed.query else "serial"
            with STATE_LOCK:
                RUNTIME_STATE["mode"] = mode
                RUNTIME_STATE["error"] = ""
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
