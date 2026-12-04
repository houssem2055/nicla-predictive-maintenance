#!/usr/bin/env python3
"""
Edge Impulse Serial Data Recorder & Uploader (Pure Python Alternative)
----------------------------------------------------------------------
بديل خفيف لـ edge-impulse-data-forwarder يعمل بدون الحاجة إلى Node/Visual Studio C++.
يقرأ عينات التسارع (accX, accY, accZ) من Arduino Nicla Voice عبر المنفذ التسلسلي
ويرفعها مباشرة إلى مشروعك في Edge Impulse أو يحفظها كملف CSV.
"""

import argparse
import csv
import json
import time
import serial
import requests


EI_INGESTION_URL = "https://ingestion.edgeimpulse.com/api/training/data"


def record_samples(port: str, baud: int, duration_sec: float, rate_hz: int) -> list:
    target_samples = int(duration_sec * rate_hz)
    values = []
    print(f"Opening {port} at {baud} baud. Recording {duration_sec}s ({target_samples} samples)...")
    with serial.Serial(port, baud, timeout=2) as ser:
        time.sleep(1.0)
        ser.reset_input_buffer()
        while len(values) < target_samples:
            line = ser.readline().decode("utf-8", errors="ignore").strip()
            parts = line.split(",")
            if len(parts) == 3:
                try:
                    values.append([float(parts[0]), float(parts[1]), float(parts[2])])
                except ValueError:
                    continue
    print(f"Recorded {len(values)} samples.")
    return values


def save_csv(values: list, out_path: str, rate_hz: int) -> None:
    interval_ms = 1000.0 / rate_hz
    with open(out_path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp", "accX", "accY", "accZ"])
        for idx, row in enumerate(values):
            writer.writerow([f"{idx * interval_ms:.2f}", row[0], row[1], row[2]])
    print(f"Saved CSV to {out_path}")


def upload_to_edge_impulse(values: list, label: str, api_key: str, rate_hz: int) -> None:
    interval_ms = 1000.0 / rate_hz
    payload = {
        "protected": {"ver": "v1", "alg": "none"},
        "payload": {
            "device_name": "nicla_voice_01",
            "device_type": "ARDUINO_NICLA_VOICE",
            "interval_ms": interval_ms,
            "sensors": [
                {"name": "accX", "units": "m/s2"},
                {"name": "accY", "units": "m/s2"},
                {"name": "accZ", "units": "m/s2"},
            ],
            "values": values,
        },
    }
    headers = {
        "x-api-key": api_key,
        "x-label": label,
        "x-file-name": f"{label}.{int(time.time())}.json",
        "Content-Type": "application/json",
    }
    resp = requests.post(EI_INGESTION_URL, headers=headers, data=json.dumps(payload), timeout=30)
    if resp.status_code in (200, 201):
        print(f"Uploaded '{label}' to Edge Impulse successfully: {resp.text}")
    else:
        print(f"Upload failed ({resp.status_code}): {resp.text}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Nicla Voice Edge Impulse Serial Uploader")
    parser.add_argument("--port", required=True, help="COM port (e.g. COM3)")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--label", required=True, help="Sample label (Normal, Imbalance, Fault, Idle)")
    parser.add_argument("--duration", type=float, default=10.0, help="Recording duration in seconds")
    parser.add_argument("--rate", type=int, default=200, help="Sampling rate in Hz")
    parser.add_argument("--api-key", help="Edge Impulse project API key (ei_...)")
    parser.add_argument("--csv", help="Optional path to save CSV locally")
    args = parser.parse_args()

    values = record_samples(args.port, args.baud, args.duration, args.rate)
    if args.csv:
        save_csv(values, args.csv, args.rate)
    if args.api_key:
        upload_to_edge_impulse(values, args.label, args.api_key, args.rate)


if __name__ == "__main__":
    main()
