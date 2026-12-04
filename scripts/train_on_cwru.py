#!/usr/bin/env python3
"""
Trains the built-in TinyML fallback model (FFT + 2-Layer MLP) on the real
CWRU Bearing dataset (dataset_cwru_real/) and exports:
  firmware/nicla_voice_pdm_node/tinyml_model.h
"""

import csv
import glob
import os
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CWRU_DIR = os.path.join(BASE_DIR, "dataset_cwru_real")
MODEL_H_PATH = os.path.join(BASE_DIR, "firmware", "nicla_voice_pdm_node", "tinyml_model.h")

SAMPLE_RATE_HZ = 800
WINDOW_SAMPLES = 400  # 500ms @ 800Hz
LABELS = ["Normal", "Inner_Race_Fault", "Ball_Fault", "Outer_Race_Fault"]


def load_csv(path: str) -> np.ndarray:
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append([float(r["accX"]), float(r["accY"]), float(r["accZ"])])
    return np.array(rows, dtype=np.float32)


def extract_features(window: np.ndarray) -> np.ndarray:
    centered = window - np.mean(window, axis=0, keepdims=True)
    rms_xyz = np.sqrt(np.mean(centered ** 2, axis=0))
    mag_dyn = np.sqrt(np.sum(centered ** 2, axis=1))
    peak_dyn = float(np.max(mag_dyn))
    rms_total = float(np.sqrt(np.mean(mag_dyn ** 2))) + 1e-6
    crest = peak_dyn / rms_total

    fft_vals = np.abs(np.fft.rfft(mag_dyn)) / len(mag_dyn)
    freqs = np.fft.rfftfreq(len(mag_dyn), d=1.0 / SAMPLE_RATE_HZ)

    low_e = float(np.sum(fft_vals[(freqs >= 15) & (freqs < 100)] ** 2))
    mid_e = float(np.sum(fft_vals[(freqs >= 100) & (freqs < 250)] ** 2))
    high_e = float(np.sum(fft_vals[(freqs >= 250) & (freqs <= 400)] ** 2))
    return np.array([rms_xyz[0], rms_xyz[1], rms_xyz[2], low_e, mid_e, high_e, peak_dyn, crest], dtype=np.float32)


def load_split(split: str):
    Xs, ys = [], []
    for path in sorted(glob.glob(os.path.join(CWRU_DIR, split, "*.csv"))):
        label = os.path.basename(path).split(".")[0]
        if label not in LABELS:
            continue
        cls_idx = LABELS.index(label)
        raw = load_csv(path)
        for start in range(0, len(raw) - WINDOW_SAMPLES + 1, WINDOW_SAMPLES):
            Xs.append(extract_features(raw[start : start + WINDOW_SAMPLES]))
            ys.append(cls_idx)
    return np.array(Xs, dtype=np.float32), np.array(ys, dtype=np.int64)


def softmax(z):
    e = np.exp(z - np.max(z, axis=1, keepdims=True))
    return e / np.sum(e, axis=1, keepdims=True)


def train_mlp(X_train, y_train, hidden_dim=24, epochs=1000, lr=0.05, seed=42):
    rng = np.random.default_rng(seed)
    in_dim = X_train.shape[1]
    out_dim = len(LABELS)
    W1 = rng.normal(0, 0.2, (in_dim, hidden_dim)).astype(np.float32)
    b1 = np.zeros(hidden_dim, dtype=np.float32)
    W2 = rng.normal(0, 0.2, (hidden_dim, out_dim)).astype(np.float32)
    b2 = np.zeros(out_dim, dtype=np.float32)
    y_oh = np.eye(out_dim, dtype=np.float32)[y_train]
    n = len(X_train)

    for _ in range(epochs):
        h_raw = X_train @ W1 + b1
        h = np.maximum(0.0, h_raw)
        probs = softmax(h @ W2 + b2)
        d_logits = (probs - y_oh) / n
        W2 -= lr * (h.T @ d_logits)
        b2 -= lr * np.sum(d_logits, axis=0)
        dh = (d_logits @ W2.T) * (h_raw > 0)
        W1 -= lr * (X_train.T @ dh)
        b1 -= lr * np.sum(dh, axis=0)
    return W1, b1, W2, b2


def fmt_array(arr: np.ndarray) -> str:
    return ", ".join(f"{float(v):.6f}f" for v in arr.flatten())


def export_c_header(mean, std, W1, b1, W2, b2):
    in_dim, hidden_dim = W1.shape
    out_dim = W2.shape[1]
    labels_c = ", ".join(f'"{lbl}"' for lbl in LABELS)
    content = f"""#ifndef TINYML_MODEL_H
#define TINYML_MODEL_H

#include <math.h>

// Auto-generated TinyML Predictive Maintenance Model trained on Real CWRU Bearing Data
// Classes: 0=Normal, 1=Inner_Race_Fault, 2=Ball_Fault, 3=Outer_Race_Fault

#define TINYML_IN_DIM {in_dim}
#define TINYML_HIDDEN_DIM {hidden_dim}
#define TINYML_OUT_DIM {out_dim}

static const char* TINYML_LABELS[TINYML_OUT_DIM] = {{{labels_c}}};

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

  float low_e = 0, mid_e = 0, high_e = 0;
  // 500ms @ 800Hz -> bin resolution = 2Hz/bin; k=8..200 covers 16Hz..400Hz
  const float two_pi_over_n = 6.2831853f / (float)n_samples;
  for (int k = 8; k <= 200; k++) {{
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
    if (k < 50) low_e += p;
    else if (k < 125) mid_e += p;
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
    X_train, y_train = load_split("training")
    X_test, y_test = load_split("testing")

    mean = np.mean(X_train, axis=0)
    std = np.std(X_train, axis=0) + 1e-6
    X_train_n = (X_train - mean) / std
    X_test_n = (X_test - mean) / std

    W1, b1, W2, b2 = train_mlp(X_train_n, y_train)
    train_acc = np.mean(np.argmax(softmax(np.maximum(0.0, X_train_n @ W1 + b1) @ W2 + b2), axis=1) == y_train) * 100.0
    test_acc = np.mean(np.argmax(softmax(np.maximum(0.0, X_test_n @ W1 + b1) @ W2 + b2), axis=1) == y_test) * 100.0

    print(f"Real CWRU Train windows: {len(X_train)} | Test windows: {len(X_test)}")
    print(f"Real CWRU Train Accuracy: {train_acc:.2f}% | Test Accuracy: {test_acc:.2f}%")
    export_c_header(mean, std, W1, b1, W2, b2)


if __name__ == "__main__":
    main()
