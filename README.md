# نظام الصيانة التنبؤية للمحركات والمضخات — Industry 4.0 Predictive Maintenance

مشروع متكامل للصيانة التنبؤية (**Predictive Maintenance - PdM**) في بيئة **الصناعة 4.0** يعتمد على لوحة **Arduino Pro Nicla Voice** كعقدة ذكاء اصطناعي على الحافة (**Edge AI Node**)، مع بوابة **ESP32** لتحويل تنبيهات البلوتوث (**BLE**) إلى بروتوكول **MQTT**، ولوحة مراقبة وتسجيل أحداث بلغة **Python**.

---

## فهرس المحتويات
1. [نظرة عامة ومعمارية النظام](#1-نظرة-عامة-ومعمارية-النظام)
2. [المتطلبات المادية والبرمجية](#2-المتطلبات-المادية-والبرمجية)
3. [هيكل ملفات المشروع](#3-هيكل-ملفات-المشروع)
4. [الخطوة 1: تجهيز بيئة Arduino IDE لـ Nicla Voice](#4-الخطوة-1-تجهيز-بيئة-arduino-ide-لـ-nicla-voice)
5. [الخطوة 2: جمع وتجهيز البيانات (Dataset)](#5-الخطوة-2-جمع-وتجهيز-البيانات-dataset)
6. [الخطوة 3: التدريب على منصة Edge Impulse بالتفصيل](#6-الخطوة-3-التدريب-على-منصة-edge-impulse-بالتفصيل)
7. [الخطوة 4: النموذج المدمج البديل (Built-in TinyML)](#7-الخطوة-4-النموذج-المدمج-البديل-built-in-tinyml)
8. [الخطوة 5: تشغيل عقدة Nicla Voice (Edge AI + BLE)](#8-الخطوة-5-تشغيل-عقدة-nicla-voice-edge-ai--ble)
9. [الخطوة 6: إعداد وتشغيل بوابة ESP32 (BLE إلى MQTT)](#9-الخطوة-6-إعداد-وتشغيل-بوابة-esp32-ble-إلى-mqtt)
10. [الخطوة 7: تشغيل لوحة المراقبة بلغة Python](#10-الخطوة-7-تشغيل-لوحة-المراقبة-بلغة-python)
11. [استكشاف الأخطاء وحلولها](#11-استكشاف-الأخطاء-وحلولها)

---

## 1. نظرة عامة ومعمارية النظام

يقوم النظام بمراقبة اهتزازات المحركات والمضخات الصناعية في الزمن الحقيقي محلياً على اللوحة، دون إرسال البيانات الخام إلى السحابة، مما يوفّر الطاقة وعرض النطاق ويعطي استجابة فورية:

```text
[المحرك / المضخة الصناعية]
          │ (اهتزاز ميكانيكي 3 محاور)
          ▼
[Arduino Pro Nicla Voice]
  ├─ مستشعر BMI270 (عبر Syntiant NDP120) بمعدل 200 Hz
  ├─ معالجة Edge AI (Edge Impulse FFT + Keras NN + Anomaly Detection)
  ├─ فلتر منع الإنذارات الكاذبة (3 نوافذ متتالية)
  └─ إرسال النتيجة عبر BLE 5.0 (nRF52832): "STATE|SCORE"
          │
          ▼ (Bluetooth Low Energy)
[بوابة ESP32 IIoT Gateway]
  ├─ BLE Client يتصل بـ Nicla_Motor_01
  └─ تحويل الرسالة إلى JSON ونشرها عبر Wi-Fi / MQTT
          │
          ▼ (MQTT Topic: factory/motor01/pdm)
[لوحة المراقبة Python (pdm_monitor.py)]
  ├─ عرض التنبيهات الحية ([OK] / [WARNING] / [CRITICAL FAULT])
  └─ حفظ السجل التاريخي في dashboard/pdm_events.csv
```

---

## 2. المتطلبات المادية والبرمجية

### العتاد (Hardware)
1. **Arduino Pro Nicla Voice** (تحتوي على معالج nRF52832 + معالج عصبي Syntiant NDP120 + مستشعر حركة BMI270 + ميكروفون IM69D130).
2. **ESP32 DevKit** (بوابة ربط BLE بـ Wi-Fi / MQTT).
3. **قاعدة تثبيت صلبة**: مغناطيس صناعي قوي أو برغي/إيبوكسي لتثبيت اللوحة مباشرة على الهيكل المعدني للمحرك قرب المحامل (Bearings). *(تجنب المطاط أو الإسفنج لأنه يمتص الاهتزاز).*
4. **مصدر طاقة**: كابل USB-C (5V) أو بطارية LiPo (3.7V).
5. **اختياري للبيئة الصناعية**: علبة حماية **IP65** مع غشاء صوتي مقاوم للماء والغبار (ePTFE) أمام الميكروفون.

### البرمجيات (Software)
* **Arduino IDE** (الإصدار 2.x).
* **Python 3.10+** (تم الاختبار على Python 3.12).
* **خادم MQTT (Broker)** مثل `Mosquitto` (للتشغيل الفعلي مع ESP32).

---

## 3. هيكل ملفات المشروع

```text
nicla-predictive-maintenance/
├── .gitignore                                      # استبعاد الملفات المؤقتة وسجلات CSV
├── README.md                                       # هذا الدليل التفصيلي
├── dataset/                                        # بيانات الاهتزاز (200 Hz, CSV)
│   ├── training/                                   # 32 ملف تدريب (8 لكل فئة)
│   └── testing/                                    # 12 ملف اختبار (3 لكل فئة)
├── edge_impulse_library/
│   └── Predictive_Maintenance_inferencing.zip      # مكتبة Arduino المدربة والمصدرة من Edge Impulse
├── firmware/
│   ├── nicla_voice_data_collector/
│   │   └── nicla_voice_data_collector.ino          # كود قراءة BMI270 وإرسال CSV عبر Serial
│   ├── nicla_voice_pdm_node/
│   │   ├── nicla_voice_pdm_node.ino                # كود العقدة الذكية + BLE
│   │   └── tinyml_model.h                          # نموذج TinyML محلي بديل (FFT + MLP)
│   └── esp32_ble_mqtt_gateway/
│       └── esp32_ble_mqtt_gateway.ino              # كود بوابة ESP32 (BLE -> MQTT)
├── scripts/
│   ├── requirements.txt                            # حزم Python (pyserial, requests)
│   ├── prepare_and_train.py                        # توليد البيانات + تدريب نموذج TinyML المحلي
│   ├── ei_serial_recorder.py                       # تسجيل من المنفذ التسلسلي ورفعه لـ Edge Impulse
│   ├── ei_upload_dataset.py                        # رفع مجلد dataset/ بالكامل إلى Edge Impulse API
│   └── collect_edge_impulse.bat                    # اختصار لتشغيل edge-impulse-data-forwarder
└── dashboard/
    ├── requirements.txt                            # حزمة paho-mqtt
    └── pdm_monitor.py                              # لوحة مراقبة حية + وضع محاكاة (--simulate)
```

---

## 4. الخطوة 1: تجهيز بيئة Arduino IDE لـ Nicla Voice

1. افتح **Arduino IDE** -> **Boards Manager**.
2. ابحث عن **`Arduino Mbed OS Nicla Boards`** وقم بتثبيتها.
3. من **Library Manager**، ابحث عن **`ArduinoBLE`** وقم بتثبيتها.
4. **ملاحظة مهمة لمستشعر BMI270 على Nicla Voice:**
   على عكس لوحة Nicla Sense ME، يتصل مستشعر `BMI270` في Nicla Voice عبر معالج **Syntiant NDP120** باستخدام مكتبة `NDP.h` وملف `BMI270_Init.h`.
   * إذا ظهر خطأ يفيد بعدم العثور على `BMI270_Init.h` عند الترجمة، افتح في Arduino IDE:
     `File -> Examples -> NDP -> SensorTest`
     ثم انسخ ملف `BMI270_Init.h` إلى مجلد السكيتش الذي ترفعه.

---

## 5. الخطوة 2: جمع وتجهيز البيانات (Dataset)

### أ) البيانات الجاهزة في المستودع (`dataset/`)
تم توليد مجموعة بيانات اهتزازات ثلاثية المحاور (`timestamp,accX,accY,accZ`) بمعدل **`200 Hz`** (فاصل `5 ms` بين العينات، مدة كل ملف `5 ثوانٍ` = `1000` عينة) مقسمة إلى **4 فئات**:
* **`Idle`**: المحرك متوقف (ضجيج أرضية خفيف).
* **`Normal`**: تشغيل سليم (~1500 RPM / تردد أساسي ~25 Hz).
* **`Imbalance`**: عدم اتزان ميكانيكي (ارتفاع واضح في توافقيات $1\times$ و $2\times$ RPM).
* **`Bearing_Fault`**: عطل في المحامل/الرولمان بلي (نبضات عالية التردد 70–90 Hz مع ضجيج واسع النطاق).

عدد الملفات:
* `dataset/training/`: **32 ملفاً** (8 ملفات × 4 فئات).
* `dataset/testing/`: **12 ملفاً** (3 ملفات × 4 فئات).

### ب) جمع بيانات حقيقية من محركك (عند ربط اللوحة)
1. ارفع السكيتش [nicla_voice_data_collector.ino](firmware/nicla_voice_data_collector/nicla_voice_data_collector.ino) على **Nicla Voice**.
2. يقوم الكود بتهيئة `NDP.begin()` وقراءة السجل `0x0C` من `BMI270` بمعدل `200 Hz` وتحويل القيم إلى $m/s^2$ وإرسالها بصيغة:
   ```text
   accX,accY,accZ
   ```
3. لتسجيل البيانات ورفعها إلى Edge Impulse دون الحاجة إلى `edge-impulse-cli` (الذي يتطلب Visual Studio C++ Build Tools على Windows مع Node.js v26 لبناء `@serialport/bindings`):
   ```powershell
   pip install -r scripts/requirements.txt
   python scripts/ei_serial_recorder.py --port COM3 --label Normal --duration 15 --api-key YOUR_INGESTION_KEY
   ```

---

## 6. الخطوة 3: التدريب على منصة Edge Impulse بالتفصيل

تم تنفيذ الخطوات التالية فعلياً على مشروع Edge Impulse (**ID: `1183287`**):

1. **رفع البيانات:**
   باستخدام [ei_upload_dataset.py](scripts/ei_upload_dataset.py):
   ```powershell
   python scripts/ei_upload_dataset.py --api-key YOUR_EI_API_KEY
   ```
   حيث تم رفع جميع الـ 44 ملفاً إلى `training` و `testing`.

2. **تصميم الـ Impulse (Impulse Design):**
   * **Input Block (Time series data):**
     * `Window size`: `1000 ms`
     * `Window increase`: `1000 ms`
     * `Frequency`: `200 Hz`
   * **Processing Block (DSP):**
     * `Spectral Analysis (FFT)` على المحاور الثلاثة: `accX`, `accY`, `accZ`.
   * **Learning Blocks:**
     * `Classification (Keras Neural Network)` لتصنيف الفئات الأربع.
     * `Anomaly Detection (K-means)` لاكتشاف أي اهتزاز غريب لم يُدرّب عليه النموذج مسبقاً.

3. **توليد الميزات والتدريب:**
   * تم تشغيل توليد الميزات (`generate-features`)، ثم تدريب الشبكة العصبية (`128` عينة تدريب، `32` عينة تحقق)، وتدريب كاشف الشذوذ (`K-means`).

4. **تصدير المكتبة:**
   * تم بناء وتنزيل مكتبة Arduino بصيغة **int8 Quantized (TFLite)** وحفظها في:
     `edge_impulse_library/Predictive_Maintenance_inferencing.zip`

---

## 7. الخطوة 4: النموذج المدمج البديل (Built-in TinyML)

بالإضافة إلى نموذج Edge Impulse، يحتوي المشروع على نموذج TinyML محلي مدرب بـ Python في [prepare_and_train.py](scripts/prepare_and_train.py):
* يستخرج **8 ميزات** من كل نافذة (ثانية واحدة = 200 عينة):
  1. `rms_x`, `rms_y`, `rms_z` (الجذر التربيعي لمتوسط مربع الاهتزاز لكل محور بعد إزالة DC).
  2. `low_band_energy` (طاقة الترددات `15–35 Hz` عبر DFT).
  3. `mid_band_energy` (طاقة الترددات `35–65 Hz`).
  4. `high_band_energy` (طاقة الترددات `65–100 Hz`).
  5. `peak_dyn` (أقصى ذروة اهتزاز ديناميكي).
  6. `crest_factor` (نسبة الذروة إلى RMS).
* شبكة عصبية (`2-Layer MLP`: 8 مدخلات -> 16 خلية ReLU -> 4 مخرجات Softmax).
* **نتائج الاختبار المحلي:** دقة التدريب **99.38%** ودقة الاختبار **100.00%**.
* تم تصدير الأوزان ومعاملات التطبيع (`MEAN`, `STD`, `W1`, `B1`, `W2`, `B2`) إلى [tinyml_model.h](firmware/nicla_voice_pdm_node/tinyml_model.h).

---

## 8. الخطوة 5: تشغيل عقدة Nicla Voice (Edge AI + BLE)

1. في **Arduino IDE**، أضف مكتبة Edge Impulse:
   `Sketch -> Include Library -> Add .ZIP Library...` واختر `edge_impulse_library/Predictive_Maintenance_inferencing.zip`.
2. افتح [nicla_voice_pdm_node.ino](firmware/nicla_voice_pdm_node/nicla_voice_pdm_node.ino).
   * الوضع المفعّل حالياً هو `#define USE_EDGE_IMPULSE`.
   * *(للتبديل إلى النموذج المحلي `tinyml_model.h`، علّق السطر `#define USE_EDGE_IMPULSE`).*
3. اختر اللوحة **Arduino Nicla Voice** ثم اضغط **Upload**.

### مواصفات خدمة BLE في الكود
* **اسم الجهاز:** `Nicla_Motor_01`
* **Service UUID:** `19B10000-E8F2-537E-4F6C-D104768A1214`
* **Characteristic UUID (Read | Notify):** `19B10001-E8F2-537E-4F6C-D104768A1214`
* **صيغة الرسالة:** `STATE|SCORE` (مثال: `OK:Normal|0.05` أو `WARN:Imbalance|0.72` أو `FAULT:Bearing_Fault|0.88`).
* **منع الإنذارات الكاذبة:** لا تتحول الحالة إلى `FAULT` إلا بعد رصد العطل في **3 نوافذ متتالية** (`CONSECUTIVE_FAULT_THRESHOLD = 3`).

---

## 9. الخطوة 6: إعداد وتشغيل بوابة ESP32 (BLE إلى MQTT)

1. في **Arduino IDE**، ثبّت مكتبة **`PubSubClient`** من Library Manager.
2. افتح [esp32_ble_mqtt_gateway.ino](firmware/esp32_ble_mqtt_gateway/esp32_ble_mqtt_gateway.ino) وعدّل الإعدادات التالية:
   ```cpp
   const char* WIFI_SSID     = "YOUR_WIFI_SSID";
   const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
   const char* MQTT_BROKER   = "192.168.1.100";
   ```
3. ارفع الكود على لوحة **ESP32**.
4. بمجرد اتصال ESP32 بـ `Nicla_Motor_01`، سينشر كل تنبيه إلى الموضوع `factory/motor01/pdm` بصيغة JSON:
   ```json
   {"device":"Nicla_Motor_01","status":"FAULT:Bearing_Fault","score":0.88}
   ```

---

## 10. الخطوة 7: تشغيل لوحة المراقبة بلغة Python

### أ) تثبيت المتطلبات
```powershell
cd dashboard
pip install -r requirements.txt
```

### ب) اختبار اللوحة فوراً (وضع المحاكاة — بدون أجهزة)
```powershell
python pdm_monitor.py --simulate
```
سيعرض السكربت محاكاة لحالات `OK` و `WARNING` و `CRITICAL FAULT` ويحفظها في `dashboard/pdm_events.csv`.

### ج) التشغيل الحقيقي مع خادم MQTT
```powershell
python pdm_monitor.py --broker 192.168.1.100 --port 1883 --topic factory/motor01/pdm
```

---

## 11. استكشاف الأخطاء وحلولها

| المشكلة | السبب المحتمل | الحل |
| :--- | :--- | :--- |
| فشل تثبيت `edge-impulse-cli` عبر `npm` | حزمة `@serialport/bindings` تحتاج Visual Studio C++ Build Tools على Windows | استخدم سكربتات Python البديلة في `scripts/ei_serial_recorder.py` و `scripts/ei_upload_dataset.py` |
| خطأ `BMI270_Init.h: No such file` | الملف غير منسوخ لمجلد السكيتش | انسخ `BMI270_Init.h` من `File -> Examples -> NDP -> SensorTest` إلى مجلد السكيتش |
| خطأ `npm.ps1 cannot be loaded` في PowerShell | سياسة تنفيذ السكربتات في Windows مقيدة | استخدم `npm.cmd` بدلاً من `npm` |
| إنذارات كاذبة عند تشغيل المحرك | الاهتزاز الطبيعي مرتفع أو التثبيت غير محكم | ثبّت اللوحة بصلابة على جسم المحرك، ودرب النموذج على بيانات المحرك الفعلية تحت أحمال مختلفة |
