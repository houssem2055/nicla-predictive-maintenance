# Industry 4.0 Predictive Maintenance — Arduino Pro Nicla Voice

An end-to-end **Predictive Maintenance (PdM)** system for industrial motors and pumps built on **Arduino Pro Nicla Voice** as an **Edge AI Node**, an **ESP32** as a **BLE-to-MQTT IIoT Gateway**, and a **Python** monitoring dashboard with CSV event logging.

---

## Table of Contents
1. [Overview & System Architecture](#1-overview--system-architecture)
2. [Hardware & Software Prerequisites](#2-hardware--software-prerequisites)
3. [Repository Structure](#3-repository-structure)
4. [Step 1: Arduino IDE Setup for Nicla Voice](#4-step-1-arduino-ide-setup-for-nicla-voice)
5. [Step 2: Data Collection & Dataset](#5-step-2-data-collection--dataset)
6. [Step 3: Training on Edge Impulse (Step-by-Step)](#6-step-3-training-on-edge-impulse-step-by-step)
7. [Step 4: Built-in TinyML Fallback Model](#7-step-4-built-in-tinyml-fallback-model)
8. [Step 5: Running the Nicla Voice Edge Node (Edge AI + BLE)](#8-step-5-running-the-nicla-voice-edge-node-edge-ai--ble)
9. [Step 6: Setting Up the ESP32 Gateway (BLE to MQTT)](#9-step-6-setting-up-the-esp32-gateway-ble-to-mqtt)
10. [Step 7: Running the Python Monitoring Dashboard](#10-step-7-running-the-python-monitoring-dashboard)
11. [Troubleshooting](#11-troubleshooting)

---

## 1. Overview & System Architecture

The system monitors 3-axis motor/pump vibrations locally at the edge in real time—without streaming raw sensor data to the cloud—reducing power consumption, bandwidth usage, and latency:

```text
[Industrial Motor / Pump]
          │ (3-axis mechanical vibration)
          ▼
[Arduino Pro Nicla Voice]
  ├─ Bosch BMI270 IMU (via Syntiant NDP120) @ 200 Hz
  ├─ Edge AI Inference (Edge Impulse FFT + Keras NN + Anomaly Detection)
  ├─ False-alarm debouncing filter (3 consecutive fault windows)
  └─ BLE 5.0 Notification (nRF52832): "STATE|SCORE"
          │
          ▼ (Bluetooth Low Energy)
[ESP32 IIoT Gateway]
  ├─ BLE Client connected to Nicla_Motor_01
  └─ Converts payload to JSON & publishes over Wi-Fi / MQTT
          │
          ▼ (MQTT Topic: factory/motor01/pdm)
[Python Monitoring Dashboard (pdm_monitor.py)]
  ├─ Live terminal alerts ([OK] / [WARNING] / [CRITICAL FAULT])
  └─ Historical event logging to dashboard/pdm_events.csv
```

---

## 2. Hardware & Software Prerequisites

### Hardware
1. **Arduino Pro Nicla Voice** (nRF52832 MCU + Syntiant NDP120 Neural Decision Processor + Bosch BMI270 6-axis IMU + Infineon IM69D130 PDM microphone).
2. **ESP32 DevKit** (bridges BLE notifications to Wi-Fi / MQTT).
3. **Rigid Mounting Base**: Industrial magnet, screw mount, or epoxy directly onto the motor/pump housing near the bearings. *(Avoid foam or rubber pads, as they dampen high-frequency vibrations.)*
4. **Power Supply**: USB-C (5V) or a 3.7V LiPo battery.
5. **Optional for Factory Floors**: **IP65** protective enclosure with an **ePTFE acoustic membrane** over the microphone port to block dust and oil.

### Software
* **Arduino IDE** (v2.x).
* **Python 3.10+** (tested on Python 3.12).
* **MQTT Broker** such as `Mosquitto` (for live ESP32-to-dashboard streaming).

---

## 3. Repository Structure

```text
nicla-predictive-maintenance/
├── .gitignore                                      # Ignores temporary build files and CSV logs
├── README.md                                       # This detailed step-by-step guide
├── dataset/                                        # 200 Hz 3-axis vibration CSV dataset
│   ├── training/                                   # 32 training files (8 per class)
│   └── testing/                                    # 12 testing files (3 per class)
├── edge_impulse_library/
│   └── Predictive_Maintenance_inferencing.zip      # Trained & exported Edge Impulse Arduino library
├── firmware/
│   ├── nicla_voice_data_collector/
│   │   └── nicla_voice_data_collector.ino          # Reads BMI270 via NDP120 & streams CSV over Serial
│   ├── nicla_voice_pdm_node/
│   │   ├── nicla_voice_pdm_node.ino                # Edge AI inference + BLE GATT server
│   │   └── tinyml_model.h                          # Built-in TinyML fallback model (FFT + 2-Layer MLP)
│   └── esp32_ble_mqtt_gateway/
│       └── esp32_ble_mqtt_gateway.ino              # ESP32 BLE client -> MQTT JSON publisher
├── scripts/
│   ├── requirements.txt                            # Python dependencies (pyserial, requests)
│   ├── prepare_and_train.py                        # Generates dataset & trains local TinyML model
│   ├── ei_serial_recorder.py                       # Captures Serial data & uploads to Edge Impulse
│   ├── ei_upload_dataset.py                        # Bulk-uploads dataset/ to Edge Impulse API
│   └── collect_edge_impulse.bat                    # Shortcut to launch edge-impulse-data-forwarder
└── dashboard/
    ├── requirements.txt                            # paho-mqtt
    └── pdm_monitor.py                              # Live MQTT monitor + --simulate mode
```

---

## 4. Step 1: Arduino IDE Setup for Nicla Voice

1. Open **Arduino IDE** -> **Boards Manager**.
2. Search for **`Arduino Mbed OS Nicla Boards`** and install it.
3. Open **Library Manager**, search for **`ArduinoBLE`**, and install it.
4. **Important Note on BMI270 on Nicla Voice:**
   Unlike the Nicla Sense ME, the **BMI270** IMU on the **Nicla Voice** is wired through the **Syntiant NDP120** processor and accessed using `NDP.h` and `BMI270_Init.h`.
   * If the compiler reports `BMI270_Init.h: No such file or directory`, open:
     `File -> Examples -> NDP -> SensorTest`
     and copy `BMI270_Init.h` into the sketch folder you are compiling.

---

## 5. Step 2: Data Collection & Dataset

### A) Pre-generated Dataset Included (`dataset/`)
A 3-axis accelerometer dataset (`timestamp,accX,accY,accZ`) sampled at **`200 Hz`** (`5 ms` interval, `5 seconds` = `1000` samples per file) is included across **4 classes**:
* **`Idle`**: Motor off (low-level ambient floor noise).
* **`Normal`**: Healthy operation (~1500 RPM / ~25 Hz fundamental frequency).
* **`Imbalance`**: Mechanical unbalance / looseness (elevated $1\times$ and $2\times$ RPM harmonics).
* **`Bearing_Fault`**: Bearing defect impulses (high-frequency 70–90 Hz components + broadband noise).

Split:
* `dataset/training/`: **32 files** (8 files × 4 classes).
* `dataset/testing/`: **12 files** (3 files × 4 classes).

### B) Collecting Real Data from Your Own Motor
1. Flash [nicla_voice_data_collector.ino](firmware/nicla_voice_data_collector/nicla_voice_data_collector.ino) onto your **Nicla Voice**.
2. The sketch initializes `NDP.begin()`, reads register `0x0C` from `BMI270` at `200 Hz`, converts raw values to $m/s^2$, and streams:
   ```text
   accX,accY,accZ
   ```
3. To record and upload directly to Edge Impulse without needing `edge-impulse-cli` (which requires Visual Studio C++ Build Tools on Windows with Node.js v26 to compile `@serialport/bindings`):
   ```powershell
   pip install -r scripts/requirements.txt
   python scripts/ei_serial_recorder.py --port COM3 --label Normal --duration 15 --api-key YOUR_INGESTION_KEY
   ```

---

## 6. Step 3: Training on Edge Impulse (Step-by-Step)

The following pipeline was executed on Edge Impulse (Project ID: **`1183287`**):

1. **Upload Dataset:**
   Using [ei_upload_dataset.py](scripts/ei_upload_dataset.py):
   ```powershell
   python scripts/ei_upload_dataset.py --api-key YOUR_EI_API_KEY
   ```
   All 44 CSV files were uploaded to `training` and `testing`.

2. **Impulse Design:**
   * **Input Block (`Time series data`):**
     * `Window size`: `1000 ms`
     * `Window increase`: `1000 ms`
     * `Frequency`: `200 Hz`
   * **Processing Block (DSP):**
     * `Spectral Analysis (FFT)` on axes: `accX`, `accY`, `accZ`.
   * **Learning Blocks:**
     * `Classification (Keras Neural Network)` for the 4 motor states.
     * `Anomaly Detection (K-means)` to detect unseen/unexpected vibration anomalies.

3. **Feature Generation & Training:**
   * Generated spectral features (`generate-features`), trained the Keras classifier (`128` training windows, `32` validation windows), and trained the `K-means` anomaly detector.

4. **Deployment Export:**
   * Built and downloaded the **int8 Quantized (TFLite)** Arduino library to:
     `edge_impulse_library/Predictive_Maintenance_inferencing.zip`

---

## 7. Step 4: Built-in TinyML Fallback Model

In addition to the Edge Impulse library, the repository includes a standalone local TinyML model trained in Python via [prepare_and_train.py](scripts/prepare_and_train.py):
* Extracts **8 features** per 1-second (`200`-sample) window:
  1. `rms_x`, `rms_y`, `rms_z` (dynamic RMS per axis after DC removal).
  2. `low_band_energy` (DFT energy in `15–35 Hz`).
  3. `mid_band_energy` (DFT energy in `35–65 Hz`).
  4. `high_band_energy` (DFT energy in `65–100 Hz`).
  5. `peak_dyn` (peak dynamic acceleration magnitude).
  6. `crest_factor` (peak-to-RMS ratio).
* **Architecture:** `2-Layer MLP` (`8` inputs -> `16` ReLU hidden units -> `4` Softmax outputs).
* **Evaluation:** **99.38%** training accuracy and **100.00%** test accuracy on the generated dataset.
* Exported weights and normalization constants (`MEAN`, `STD`, `W1`, `B1`, `W2`, `B2`) to [tinyml_model.h](firmware/nicla_voice_pdm_node/tinyml_model.h).

---

## 8. Step 5: Running the Nicla Voice Edge Node (Edge AI + BLE)

1. In **Arduino IDE**, install the exported Edge Impulse library:
   `Sketch -> Include Library -> Add .ZIP Library...` -> select `edge_impulse_library/Predictive_Maintenance_inferencing.zip`.
2. Open [nicla_voice_pdm_node.ino](firmware/nicla_voice_pdm_node/nicla_voice_pdm_node.ino).
   * `#define USE_EDGE_IMPULSE` is enabled by default.
   * *(To switch to the built-in `tinyml_model.h` fallback, comment out `#define USE_EDGE_IMPULSE`.)*
3. Select **Arduino Nicla Voice** and click **Upload**.

### BLE GATT Specification
* **Device Name:** `Nicla_Motor_01`
* **Service UUID:** `19B10000-E8F2-537E-4F6C-D104768A1214`
* **Characteristic UUID (`BLERead | BLENotify`):** `19B10001-E8F2-537E-4F6C-D104768A1214`
* **Payload Format:** `STATE|SCORE` (e.g., `OK:Normal|0.05`, `WARN:Imbalance|0.72`, `FAULT:Bearing_Fault|0.88`).
* **Debouncing:** A `FAULT` state is only raised after **3 consecutive fault windows** (`CONSECUTIVE_FAULT_THRESHOLD = 3`).

---

## 9. Step 6: Setting Up the ESP32 Gateway (BLE to MQTT)

1. In **Arduino IDE**, install **`PubSubClient`** from Library Manager.
2. Open [esp32_ble_mqtt_gateway.ino](firmware/esp32_ble_mqtt_gateway/esp32_ble_mqtt_gateway.ino) and update your credentials:
   ```cpp
   const char* WIFI_SSID     = "YOUR_WIFI_SSID";
   const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
   const char* MQTT_BROKER   = "192.168.1.100";
   ```
3. Flash the sketch onto your **ESP32**.
4. Once connected to `Nicla_Motor_01`, every notification is published to `factory/motor01/pdm` as JSON:
   ```json
   {"device":"Nicla_Motor_01","status":"FAULT:Bearing_Fault","score":0.88}
   ```

---

## 10. Step 7: Running the Python Monitoring Dashboard

### A) Install Dependencies
```powershell
cd dashboard
pip install -r requirements.txt
```

### B) Quick Test Without Hardware (Simulation Mode)
```powershell
python pdm_monitor.py --simulate
```
Displays simulated `OK`, `WARNING`, and `CRITICAL FAULT` events and logs them to `dashboard/pdm_events.csv`.

### C) Live Mode with MQTT Broker
```powershell
python pdm_monitor.py --broker 192.168.1.100 --port 1883 --topic factory/motor01/pdm
```

---

## 11. Troubleshooting

| Issue | Likely Cause | Solution |
| :--- | :--- | :--- |
| `npm install -g edge-impulse-cli` fails | `@serialport/bindings` requires Visual Studio C++ Build Tools on Windows / Node v26 | Use the included Python scripts: `scripts/ei_serial_recorder.py` and `scripts/ei_upload_dataset.py` |
| `BMI270_Init.h: No such file or directory` | Header file not in the sketch folder | Copy `BMI270_Init.h` from `File -> Examples -> NDP -> SensorTest` into your sketch directory |
| `npm.ps1 cannot be loaded` in PowerShell | Windows PowerShell execution policy restriction | Use `npm.cmd` instead of `npm` |
| False alarms when starting the motor | High baseline vibration or loose mounting | Rigidly mount the board to the motor housing and retrain on real motor recordings across all load levels |
