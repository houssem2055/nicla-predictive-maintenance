#!/usr/bin/env python3
"""
1. Generates Edge Impulse-compatible 3-axis vibration CSV datasets:
   dataset/training/<Label>.<id>.csv
   dataset/testing/<Label>.<id>.csv
2. Trains a TinyML MLP classifier on spectral + time-domain features (200 Hz, 1s window).
3. Evaluates on the test set and exports C++ weights to:
   firmware/nicla_voice_pdm_node/tinyml_model.h
"""

import csv
import os
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET_DIR = os.path.join(BASE_DIR, "dataset")
MODEL_H_PATH = os.path.join(BASE_DIR, "firmware", "nicla_voice_pdm_node", "tinyml_model.h")

SAMPLE_RATE_HZ = 200
WINDOW_SAMPLES = 200  # 1.0 second window
LABELS = ["Idle", "Normal", "Imbalance", "Bearing_Fault"]


def synthesize_vibration(label: str, duration_sec: float, rng: np.random.Generator) -> np.ndarray:
    n = int(duration_sec * SAMPLE_RATE_HZ)
    t = np.arange(n) / SAMPLE_RATE_HZ
    rpm_hz = rng.uniform(23.5, 26.5)  # ~1500 RPM motor

    # Gravity on Z-axis (+9.81 m/s^2)
    gx, gy, gz = 0.15, -0.10, 9.81

    if label == "Idle":
        ax = gx + rng.normal(0, 0.08, n)
        ay = gy + rng.normal(0, 0.08, n)
        az = gz + rng.normal(0, 0.10, n)
    elif label == "Normal":
        amp = rng.uniform(0.6, 1.0)
        ax = gx + amp * np.sin(2 * np.pi * rpm_hz * t) + rng.normal(0, 0.25, n)
        ay = gy + amp * np.cos(2 * np.pi * rpm_hz * t) + rng.normal(0, 0.25, n)
        az = gz + 0.4 * amp * np.sin(2 * np.pi * 2 * rpm_hz * t) + rng.normal(0, 0.30, n)
    elif label == "Imbalance":
        amp = rng.uniform(2.8, 4.2)
        ax = gx + amp * np.sin(2 * np.pi * rpm_hz * t) + 0.9 * np.sin(2 * np.pi * 2 * rpm_hz * t) + rng.normal(0, 0.45, n)
        ay = gy + amp * np.cos(2 * np.pi * rpm_hz * t) + 0.9 * np.cos(2 * np.pi * 2 * rpm_hz * t) + rng.normal(0, 0.45, n)
        az = gz + 1.2 * np.sin(2 * np.pi * rpm_hz * t) + rng.normal(0, 0.40, n)
    elif label == "Bearing_Fault":
        # High-frequency bearing defect impulses (70-92 Hz) + broadband noise
        bf_hz = rng.uniform(72.0, 90.0)
        ax = gx + 1.2 * np.sin(2 * np.pi * rpm_hz * t) + 2.6 * np.sin(2 * np.pi * bf_hz * t) + rng.normal(0, 1.1, n)
        ay = gy + 1.2 * np.cos(2 * np.pi * rpm_hz * t) + 2.6 * np.cos(2 * np.pi * bf_hz * t) + rng.normal(0, 1.1, n)
        az = gz + 2.4 * np.sin(2 * np.pi * (bf_hz - 8.0) * t) + rng.normal(0, 1.2, n)
    else:
        raise ValueError(f"Unknown label: {label}")

    return np.stack([ax, ay, az], axis=1)


def save_ei_csv(path: str, data: np.ndarray) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    dt_ms = 1000.0 / SAMPLE_RATE_HZ
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "accX", "accY", "accZ"])
        for i, (x, y, z) in enumerate(data):
            w.writerow([f"{i * dt_ms:.2f}", f"{x:.5f}", f"{y:.5f}", f"{z:.5f}"])


def extract_features(window: np.ndarray) -> np.ndarray:
    """
    Extracts 8 lightweight features (easy to mirror in C++ on Cortex-M4F):
    [rms_x, rms_y, rms_z, low_energy(15-35Hz), mid_energy(35-65Hz), high_energy(65-100Hz), peak_dyn, crest_factor]
    """
    # Remove DC component per axis
    centered = window - np.mean(window, axis=0, keepdims=True)
    rms_xyz = np.sqrt(np.mean(centered ** 2, axis=0))

    mag_dyn = np.sqrt(np.sum(centered ** 2, axis=1))
    peak_dyn = float(np.max(mag_dyn))
    rms_total = float(np.sqrt(np.mean(mag_dyn ** 2))) + 1e-6
    crest = peak_dyn / rms_total

    # FFT on combined dynamic magnitude
    fft_vals = np.abs(np.fft.rfft(mag_dyn)) / len(mag_dyn)
    freqs = np.fft.rfftfreq(len(mag_dyn), d=1.0 / SAMPLE_RATE_HZ)

    low_e = float(np.sum(fft_vals[(freqs >= 15) & (freqs < 35)] ** 2))
    mid_e = float(np.sum(fft_vals[(freqs >= 35) & (freqs < 65)] ** 2))
    high_e = float(np.sum(fft_vals[(freqs >= 65) & (freqs <= 100)] ** 2))

    return np.array([rms_xyz[0], rms_xyz[1], rms_xyz[2], low_e, mid_e, high_e, peak_dyn, crest], dtype=np.float32)


def generate_dataset(rng: np.random.Generator):
    splits = {"training": (8, 5.0), "testing": (3, 5.0)}
    X_split, y_split = {}, {}

    for split_name, (n_files, dur) in splits.items():
        Xs, ys = [], []
        for cls_idx, label in enumerate(LABELS):
            for file_id in range(1, n_files + 1):
                raw = synthesize_vibration(label, dur, rng)
                csv_path = os.path.join(DATASET_DIR, split_name, f"{label}.{file_id}.csv")
                save_ei_csv(csv_path, raw)

                # Slice into non-overlapping 1s windows
                for start in range(0, len(raw) - WINDOW_SAMPLES + 1, WINDOW_SAMPLES):
                    feat = extract_features(raw[start:start + WINDOW_SAMPLES])
                    Xs.append(feat)
                    ys.append(cls_idx)
        X_split[split_name] = np.array(Xs, dtype=np.float32)
        y_split[split_name] = np.array(ys, dtype=np.int64)

    return X_split["training"], y_split["training"], X_split["testing"], y_split["testing"]


def softmax(z):
    e = np.exp(z - np.max(z, axis=1, keepdims=True))
    return e / np.sum(e, axis=1, keepdims=True)


def train_mlp(X_train, y_train, hidden_dim=16, epochs=600, lr=0.05, seed=42):
    rng = np.random.default_rng(seed)
    in_dim = X_train.shape[1]
    out_dim = len(LABELS)

    W1 = rng.normal(0, 0.2, (in_dim, hidden_dim)).astype(np.float32)
    b1 = np.zeros(hidden_dim, dtype=np.float32)
    W2 = rng.normal(0, 0.2, (hidden_dim, out_dim)).astype(np.float32)
    b2 = np.zeros(out_dim, dtype=np.float32)

    y_onehot = np.eye(out_dim, dtype=np.float32)[y_train]
    n = len(X_train)

    for _ in range(epochs):
        h_raw = X_train @ W1 + b1
        h = np.maximum(0.0, h_raw)  # ReLU
        logits = h @ W2 + b2
        probs = softmax(logits)

        d_logits = (probs - y_onehot) / n
        dW2 = h.T @ d_logits
        db2 = np.sum(d_logits, axis=0)

        dh = d_logits @ W2.T
        dh_raw = dh * (h_raw > 0)
        dW1 = X_train.T @ dh_raw
        db1 = np.sum(dh_raw, axis=0)

        W1 -= lr * dW1
        b1 -= lr * db1
        W2 -= lr * dW2
        b2 -= lr * db2

    return W1, b1, W2, b2


def predict_mlp(X, W1, b1, W2, b2):
    h = np.maximum(0.0, X @ W1 + b1)
    return softmax(h @ W2 + b2)


def fmt_array(arr: np.ndarray) -> str:
    return ", ".join(f"{float(v):.6f}f" for v in arr.flatten())


def export_c_header(mean, std, W1, b1, W2, b2) -> None:
    in_dim, hidden_dim = W1.shape
    out_dim = W2.shape[1]
    content = f"""#ifndef TINYML_MODEL_H
#define TINYML_MODEL_H

#include <math.h>

// Auto-generated TinyML Predictive Maintenance Model (FFT + 2-Layer MLP)
// Classes: 0=Idle, 1=Normal, 2=Imbalance, 3=Bearing_Fault

#define TINYML_IN_DIM {in_dim}
#define TINYML_HIDDEN_DIM {hidden_dim}
#define TINYML_OUT_DIM {out_dim}

static const char* TINYML_LABELS[TINYML_OUT_DIM] = {{"Idle", "Normal", "Imbalance", "Bearing_Fault"}};

static const float TINYML_MEAN[TINYML_IN_DIM] = {{{fmt_array(mean)}}};
static const float TINYML_STD[TINYML_IN_DIM]  = {{{fmt_array(std)}}};

static const float TINYML_W1[TINYML_IN_DIM * TINYML_HIDDEN_DIM] = {{{fmt_array(W1)}}};
static const float TINYML_B1[TINYML_HIDDEN_DIM] = {{{fmt_array(b1)}}};
static const float TINYML_W2[TINYML_HIDDEN_DIM * TINYML_OUT_DIM] = {{{fmt_array(W2)}}};
static const float TINYML_B2[TINYML_OUT_DIM] = {{{fmt_array(b2)}}};

inline void tinyml_extract_features(const float* buf, int n_samples, float* out_feat) {{
  float mean_x = 0, mean_y = 0, mean_z = 0;
  for (int i = 0; i < n_samples; i++) {{
    mean_x += buf[i * 3 + 0];
    mean_y += buf[i * 3 + 1];
    mean_z += buf[i * 3 + 2];
  }}
  mean_x /= n_samples; mean_y /= n_samples; mean_z /= n_samples;

  float sq_x = 0, sq_y = 0, sq_z = 0, sq_tot = 0, peak = 0;
  // Compute dynamic RMS and peak
  for (int i = 0; i < n_samples; i++) {{
    float dx = buf[i * 3 + 0] - mean_x;
    float dy = buf[i * 3 + 1] - mean_y;
    float dz = buf[i * 3 + 2] - mean_z;
    sq_x += dx * dx;
    sq_y += dy * dy;
    sq_z += dz * dz;
    float mag2 = dx * dx + dy * dy + dz * dz;
    sq_tot += mag2;
    float mag = sqrtf(mag2);
    if (mag > peak) peak = mag;
  }}

  out_feat[0] = sqrtf(sq_x / n_samples);
  out_feat[1] = sqrtf(sq_y / n_samples);
  out_feat[2] = sqrtf(sq_z / n_samples);
  float rms_tot = sqrtf(sq_tot / n_samples) + 1e-6f;

  // Lightweight DFT for 3 frequency bands (15-35Hz, 35-65Hz, 65-100Hz at 200Hz / 200 samples -> 1Hz/bin)
  float low_e = 0, mid_e = 0, high_e = 0;
  const float two_pi_over_n = 6.2831853f / (float)n_samples;
  for (int k = 15; k <= 100; k++) {{
    float re = 0, im = 0;
    for (int n = 0; n < n_samples; n++) {{
      float dx = buf[n * 3 + 0] - mean_x;
      float dy = buf[n * 3 + 1] - mean_y;
      float dz = buf[n * 3 + 2] - mean_z;
      float mag = sqrtf(dx * dx + dy * dy + dz * dz);
      float angle = two_pi_over_n * k * n;
      re += mag * cosf(angle);
      im -= mag * sinf(angle);
    }}
    float amp = sqrtf(re * re + im * im) / (float)n_samples;
    float p = amp * amp;
    if (k < 35) low_e += p;
    else if (k < 65) mid_e += p;
    else high_e += p;
  }}

  out_feat[3] = low_e;
  out_feat[4] = mid_e;
  out_feat[5] = high_e;
  out_feat[6] = peak;
  out_feat[7] = peak / rms_tot;
}}

inline void tinyml_predict(const float* buf, int n_samples, int* pred_class, float* confidence) {{
  float feat[TINYML_IN_DIM];
  tinyml_extract_features(buf, n_samples, feat);

  float norm_x[TINYML_IN_DIM];
  for (int i = 0; i < TINYML_IN_DIM; i++) {{
    norm_x[i] = (feat[i] - TINYML_MEAN[i]) / (TINYML_STD[i] + 1e-6f);
  }}

  float hidden[TINYML_HIDDEN_DIM];
  for (int j = 0; j < TINYML_HIDDEN_DIM; j++) {{
    float sum = TINYML_B1[j];
    for (int i = 0; i < TINYML_IN_DIM; i++) {{
      sum += norm_x[i] * TINYML_W1[i * TINYML_HIDDEN_DIM + j];
    }}
    hidden[j] = (sum > 0.0f) ? sum : 0.0f;
  }}

  float logits[TINYML_OUT_DIM];
  float max_logit = -1e9f;
  for (int k = 0; k < TINYML_OUT_DIM; k++) {{
    float sum = TINYML_B2[k];
    for (int j = 0; j < TINYML_HIDDEN_DIM; j++) {{
      sum += hidden[j] * TINYML_W2[j * TINYML_OUT_DIM + k];
    }}
    logits[k] = sum;
    if (sum > max_logit) max_logit = sum;
  }}

  float sum_exp = 0.0f;
  for (int k = 0; k < TINYML_OUT_DIM; k++) {{
    logits[k] = expf(logits[k] - max_logit);
    sum_exp += logits[k];
  }}

  int best_idx = 0;
  float best_prob = 0.0f;
  for (int k = 0; k < TINYML_OUT_DIM; k++) {{
    float p = logits[k] / sum_exp;
    if (p > best_prob) {{
      best_prob = p;
      best_idx = k;
    }}
  }}

  *pred_class = best_idx;
  *confidence = best_prob;
}}

#endif
"""
    with open(MODEL_H_PATH, "w", encoding="utf-8") as f:
        f.write(content)


def main():
    rng = np.random.default_rng(123)
    X_train, y_train, X_test, y_test = generate_dataset(rng)

    mean = np.mean(X_train, axis=0)
    std = np.std(X_train, axis=0) + 1e-6
    X_train_n = (X_train - mean) / std
    X_test_n = (X_test - mean) / std

    W1, b1, W2, b2 = train_mlp(X_train_n, y_train)

    train_preds = np.argmax(predict_mlp(X_train_n, W1, b1, W2, b2), axis=1)
    test_preds = np.argmax(predict_mlp(X_test_n, W1, b1, W2, b2), axis=1)

    train_acc = np.mean(train_preds == y_train) * 100.0
    test_acc = np.mean(test_preds == y_test) * 100.0

    print(f"Dataset generated in: {DATASET_DIR}")
    print(f"Train samples: {len(X_train)} | Test samples: {len(X_test)}")
    print(f"Train Accuracy: {train_acc:.2f}% | Test Accuracy: {test_acc:.2f}%")

    export_c_header(mean, std, W1, b1, W2, b2)
    print(f"Exported C++ TinyML model header to: {MODEL_H_PATH}")


if __name__ == "__main__":
    main()
