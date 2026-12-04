#!/usr/bin/env python3
"""
Industry 4.0 Predictive Maintenance Monitor
-------------------------------------------
يستقبل تنبيهات الصيانة التنبؤية من بوابة ESP32 عبر MQTT،
ويعرض الحالة في الطرفية، ويسجل جميع الأحداث في ملف CSV.
يدعم وضع المحاكاة (--simulate) لاختبار النظام بدون أجهزة فعلية.
"""

import argparse
import csv
import json
import os
import random
import time
from datetime import datetime


LOG_FILE = os.path.join(os.path.dirname(__file__), "pdm_events.csv")


def ensure_csv_header(path: str) -> None:
    if not os.path.exists(path):
        with open(path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "device", "status", "score"])


def log_event(device: str, status: str, score: float) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ensure_csv_header(LOG_FILE)
    with open(LOG_FILE, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([ts, device, status, f"{score:.2f}"])

    if status.startswith("FAULT"):
        badge = "[CRITICAL FAULT]"
    elif status.startswith("WARN"):
        badge = "[WARNING]"
    else:
        badge = "[OK]"

    print(f"{ts} | {badge:16s} | {device:15s} | {status:20s} | score={score:.2f}")


def run_simulation(steps: int = 8) -> None:
    print("Running in SIMULATION mode (no MQTT broker required)...")
    samples = [
        ("OK:NORMAL", 0.12),
        ("OK:NORMAL", 0.15),
        ("WARN:ELEVATED_VIB", 13.10),
        ("OK:NORMAL", 0.18),
        ("WARN:HIGH_VIB", 16.40),
        ("WARN:HIGH_VIB", 16.85),
        ("FAULT:HIGH_VIB", 17.30),
        ("OK:NORMAL", 0.14),
    ]
    for i in range(steps):
        status, base_score = samples[i % len(samples)]
        jitter = random.uniform(-0.05, 0.05)
        log_event("Nicla_Motor_01", status, max(0.0, base_score + jitter))
        time.sleep(0.4)
    print(f"Simulation complete. Events saved to: {LOG_FILE}")


def run_mqtt(broker: str, port: int, topic: str) -> None:
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        print("Error: paho-mqtt is not installed. Run: pip install -r requirements.txt")
        return

    def on_connect(client, userdata, flags, rc):
        if rc == 0:
            print(f"Connected to MQTT Broker {broker}:{port}, subscribing to '{topic}'")
            client.subscribe(topic)
        else:
            print(f"MQTT connection failed with code {rc}")

    def on_message(client, userdata, msg):
        try:
            data = json.loads(msg.payload.decode("utf-8"))
            device = str(data.get("device", "unknown"))
            status = str(data.get("status", "UNKNOWN"))
            score = float(data.get("score", 0.0))
            log_event(device, status, score)
        except Exception as exc:
            print(f"Failed to parse payload '{msg.payload}': {exc}")

    client = mqtt.Client()
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(broker, port, keepalive=60)
    client.loop_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description="Nicla Voice Predictive Maintenance Monitor")
    parser.add_argument("--broker", default="localhost", help="MQTT broker host")
    parser.add_argument("--port", type=int, default=1883, help="MQTT broker port")
    parser.add_argument("--topic", default="factory/motor01/pdm", help="MQTT topic")
    parser.add_argument("--simulate", action="store_true", help="Run local simulation without MQTT")
    args = parser.parse_args()

    if args.simulate:
        run_simulation()
    else:
        run_mqtt(args.broker, args.port, args.topic)


if __name__ == "__main__":
    main()
