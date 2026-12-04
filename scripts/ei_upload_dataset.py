#!/usr/bin/env python3
"""
Uploads all CSV files in dataset/training and dataset/testing
to your Edge Impulse project using the Edge Impulse Ingestion API.
"""

import argparse
import csv
import glob
import json
import os
import requests


def upload_csv_file(csv_path: str, category: str, api_key: str) -> bool:
    filename = os.path.basename(csv_path)
    label = filename.split(".")[0]

    values = []
    timestamps = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            timestamps.append(float(row["timestamp"]))
            values.append([float(row["accX"]), float(row["accY"]), float(row["accZ"])])

    interval_ms = (timestamps[1] - timestamps[0]) if len(timestamps) > 1 else 5.0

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

    url = f"https://ingestion.edgeimpulse.com/api/{category}/data"
    headers = {
        "x-api-key": api_key,
        "x-label": label,
        "x-file-name": filename.replace(".csv", ".json"),
        "Content-Type": "application/json",
    }
    resp = requests.post(url, headers=headers, data=json.dumps(payload), timeout=30)
    ok = resp.status_code in (200, 201)
    print(f"[{category}] {filename} ({label}) -> {'OK' if ok else resp.text}")
    return ok


def main():
    parser = argparse.ArgumentParser(description="Upload dataset/ CSVs to Edge Impulse")
    parser.add_argument("--api-key", required=True, help="Edge Impulse project API key (ei_...)")
    args = parser.parse_args()

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for category in ("training", "testing"):
        pattern = os.path.join(base_dir, "dataset", category, "*.csv")
        files = sorted(glob.glob(pattern))
        print(f"Found {len(files)} files in {category}...")
        for path in files:
            upload_csv_file(path, category, args.api_key)


if __name__ == "__main__":
    main()
