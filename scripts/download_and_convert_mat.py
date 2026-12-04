#!/usr/bin/env python3
"""
Downloads real Case Western Reserve University (CWRU) Bearing .mat files
into raw_mat_data/ (preserving original .mat files), then downsamples from
12 kHz to 200 Hz and converts them into Edge Impulse CSV format:
  dataset_cwru_real/training/<Label>.<id>.csv
  dataset_cwru_real/testing/<Label>.<id>.csv
"""

import csv
import os
import subprocess
import urllib.parse
import numpy as np
import requests
from scipy.io import loadmat
from scipy.signal import resample_poly

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_MAT_DIR = os.path.join(BASE_DIR, "raw_mat_data")
OUT_CSV_DIR = os.path.join(BASE_DIR, "dataset_cwru_real")

REPO_RAW_BASE = "https://raw.githubusercontent.com/s-whynot/CWRU-dataset/main/"

# Selected real CWRU 12 kHz files across all 4 motor loads (0, 1, 2, 3 HP) and fault sizes (007, 014)
CWRU_FILES = [
    ("Normal", "Normal/97_Normal_0.mat"),
    ("Normal", "Normal/98_Normal_1.mat"),
    ("Normal", "Normal/99_Normal_2.mat"),
    ("Normal", "Normal/100_Normal_3.mat"),
    ("Inner_Race_Fault", "12k_Drive_End_Bearing_Fault_Data/IR/007/105_0.mat"),
    ("Inner_Race_Fault", "12k_Drive_End_Bearing_Fault_Data/IR/007/106_1.mat"),
    ("Inner_Race_Fault", "12k_Drive_End_Bearing_Fault_Data/IR/007/107_2.mat"),
    ("Inner_Race_Fault", "12k_Drive_End_Bearing_Fault_Data/IR/007/108_3.mat"),
    ("Inner_Race_Fault", "12k_Drive_End_Bearing_Fault_Data/IR/014/169_0.mat"),
    ("Inner_Race_Fault", "12k_Drive_End_Bearing_Fault_Data/IR/014/170_1.mat"),
    ("Ball_Fault", "12k_Drive_End_Bearing_Fault_Data/B/007/118_0.mat"),
    ("Ball_Fault", "12k_Drive_End_Bearing_Fault_Data/B/007/119_1.mat"),
    ("Ball_Fault", "12k_Drive_End_Bearing_Fault_Data/B/007/120_2.mat"),
    ("Ball_Fault", "12k_Drive_End_Bearing_Fault_Data/B/007/121_3.mat"),
    ("Ball_Fault", "12k_Drive_End_Bearing_Fault_Data/B/014/185_0.mat"),
    ("Ball_Fault", "12k_Drive_End_Bearing_Fault_Data/B/014/186_1.mat"),
    ("Outer_Race_Fault", "12k_Drive_End_Bearing_Fault_Data/OR/007/@6/130@6_0.mat"),
    ("Outer_Race_Fault", "12k_Drive_End_Bearing_Fault_Data/OR/007/@6/131@6_1.mat"),
    ("Outer_Race_Fault", "12k_Drive_End_Bearing_Fault_Data/OR/007/@6/132@6_2.mat"),
    ("Outer_Race_Fault", "12k_Drive_End_Bearing_Fault_Data/OR/007/@6/133@6_3.mat"),
    ("Outer_Race_Fault", "12k_Drive_End_Bearing_Fault_Data/OR/014/197@6_0.mat"),
    ("Outer_Race_Fault", "12k_Drive_End_Bearing_Fault_Data/OR/014/198@6_1.mat"),
]

TARGET_HZ = 800
SRC_HZ = 12000  # 12000 / 15 = 800 Hz
DOWNSAMPLE_FACTOR = SRC_HZ // TARGET_HZ
WINDOW_SEC = 5
SAMPLES_PER_FILE = TARGET_HZ * WINDOW_SEC
MAX_FILES_PER_CLASS = 12  # Balance all 4 classes (12 CSVs each -> 48 total)
G_TO_MS2 = 9.80665


def download_mat_files():
    os.makedirs(RAW_MAT_DIR, exist_ok=True)
    local_files = []
    for label, rel_path in CWRU_FILES:
        fname = f"{label}__{os.path.basename(rel_path)}"
        local_path = os.path.join(RAW_MAT_DIR, fname)
        if not os.path.exists(local_path):
            print(f"Downloading {rel_path} -> {local_path}", flush=True)
            api_path = f"repos/s-whynot/CWRU-dataset/contents/{urllib.parse.quote(rel_path)}"
            res = subprocess.run(
                ["gh", "api", "-H", "Accept: application/vnd.github.raw", api_path],
                capture_output=True,
                check=False,
            )
            if res.returncode == 0 and len(res.stdout) > 1000:
                with open(local_path, "wb") as f:
                    f.write(res.stdout)
            else:
                url = REPO_RAW_BASE + urllib.parse.quote(rel_path)
                resp = requests.get(url, timeout=30)
                resp.raise_for_status()
                with open(local_path, "wb") as f:
                    f.write(resp.content)
        else:
            print(f"Already exists: {local_path}", flush=True)
        local_files.append((label, local_path))
    return local_files


def extract_axes_200hz(mat_path: str) -> np.ndarray:
    mat = loadmat(mat_path)
    de_key = next((k for k in mat.keys() if k.endswith("_DE_time")), None)
    fe_key = next((k for k in mat.keys() if k.endswith("_FE_time")), None)
    ba_key = next((k for k in mat.keys() if k.endswith("_BA_time")), None)

    if not de_key:
        raise KeyError(f"No *_DE_time variable found in {mat_path}")

    de = mat[de_key].squeeze().astype(np.float64) * G_TO_MS2
    fe = (mat[fe_key].squeeze().astype(np.float64) * G_TO_MS2) if fe_key else de.copy()
    ba = (mat[ba_key].squeeze().astype(np.float64) * G_TO_MS2) if ba_key else (0.5 * (de + fe))

    n_min = min(len(de), len(fe), len(ba))
    de_200 = resample_poly(de[:n_min], 1, DOWNSAMPLE_FACTOR)
    fe_200 = resample_poly(fe[:n_min], 1, DOWNSAMPLE_FACTOR)
    ba_200 = resample_poly(ba[:n_min], 1, DOWNSAMPLE_FACTOR) + G_TO_MS2  # add 1g gravity on Z

    return np.stack([de_200, fe_200, ba_200], axis=1)


def save_csv(path: str, chunk: np.ndarray) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    dt_ms = 1000.0 / TARGET_HZ
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "accX", "accY", "accZ"])
        for i, (x, y, z) in enumerate(chunk):
            w.writerow([f"{i * dt_ms:.2f}", f"{x:.5f}", f"{y:.5f}", f"{z:.5f}"])


def main():
    local_files = download_mat_files()
    counters = {}

    for label, mat_path in local_files:
        data_200 = extract_axes_200hz(mat_path)
        n_chunks = len(data_200) // SAMPLES_PER_FILE
        counters.setdefault(label, 0)

        for idx in range(n_chunks):
            if counters[label] >= MAX_FILES_PER_CLASS:
                break
            counters[label] += 1
            chunk = data_200[idx * SAMPLES_PER_FILE : (idx + 1) * SAMPLES_PER_FILE]
            split = "testing" if (counters[label] % 4 == 0) else "training"
            out_path = os.path.join(OUT_CSV_DIR, split, f"{label}.{counters[label]}.csv")
            save_csv(out_path, chunk)

        print(f"Converted {os.path.basename(mat_path)} ({label}): {n_chunks} CSV files (5s @ 200Hz each)")


if __name__ == "__main__":
    main()
