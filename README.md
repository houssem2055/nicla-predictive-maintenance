# نظام الصيانة التنبؤية للمحركات والمضخات (Industry 4.0 Predictive Maintenance)

مشروع متكامل للصيانة التنبؤية (Predictive Maintenance) يعتمد على **Arduino Pro Nicla Voice** كعقدة ذكاء اصطناعي على الحافة (**Edge AI Node**) مع بوابة **ESP32** لتحويل تنبيهات البلوتوث (**BLE**) إلى بروتوكول **MQTT** ولوحة مراقبة بلغة **Python**.

---

## هيكل المشروع

```text
nicla-predictive-maintenance/
├── README.md
├── firmware/
│   ├── nicla_voice_data_collector/
│   │   └── nicla_voice_data_collector.ino   # تجميع بيانات الاهتزاز (BMI270) لرفعها إلى Edge Impulse
│   ├── nicla_voice_pdm_node/
│   │   └── nicla_voice_pdm_node.ino         # تشغيل الاستدلال (Vibration + Anomaly) وإرسال التنبيهات عبر BLE
│   └── esp32_ble_mqtt_gateway/
│       └── esp32_ble_mqtt_gateway.ino       # استقبال BLE من Nicla Voice ونشر الحالة عبر Wi-Fi / MQTT
└── dashboard/
    ├── requirements.txt
    └── pdm_monitor.py                       # لوحة مراقبة حية في الطرفية + تسجيل التنبيهات في CSV
```

---

## المكونات المطلوبة

1. **Arduino Pro Nicla Voice** (عقدة الاستشعار على جسم المحرك/المضخة).
2. **ESP32 DevKit** (بوابة اتصال IIoT لربط BLE بشبكة المصنع عبر Wi-Fi/MQTT).
3. **قاعدة تثبيت صلبة** (مغناطيس صناعي أو برغي تثبيت على جسم المحرك لنقل الاهتزازات بدقة).
4. **بطارية LiPo 3.7V** (اختياري للتشغيل اللاسلكي) أو كابل USB-C 5V.

---

## خطوات التشغيل السريعة

### 1. تجميع البيانات وتدريب النموذج (Edge Impulse)
1. ثبّت حزمة اللوحات **Arduino Mbed OS Nicla Boards** من Boards Manager في Arduino IDE.
2. ارفع السكيتش [nicla_voice_data_collector.ino](firmware/nicla_voice_data_collector/nicla_voice_data_collector.ino) على Nicla Voice.
   > **ملاحظة:** تأكد من نسخ ملف `BMI270_Init.h` من مثال `File -> Examples -> NDP -> SensorTest` إلى نفس مجلد السكيتش إذا طلب المترجم ذلك حسب إصدار الحزمة لديك.
3. استخدم **Edge Impulse Data Forwarder** (`edge-impulse-data-forwarder`) لتسجيل 4 حالات:
   - `Idle` (المحرك متوقف)
   - `Normal` (تشغيل سليم)
   - `Imbalance` (عدم اتزان / ارتخاء ميكانيكي)
   - `Fault` (عطل محامل / تكهف مضخة)
4. في Edge Impulse، أضف:
   - **Spectral Analysis (FFT)** لاستخراج ميزات الاهتزاز.
   - **Classification (NN)** + **Anomaly Detection (K-Means)**.
5. صدّر النموذج كـ **Arduino Library** وثبّته في Arduino IDE.

### 2. تشغيل عقدة الصيانة التنبؤية على Nicla Voice
1. افتح [nicla_voice_pdm_node.ino](firmware/nicla_voice_pdm_node/nicla_voice_pdm_node.ino).
2. ثبّت مكتبة `ArduinoBLE` من Library Manager.
3. عند تفعيل نموذج Edge Impulse الحقيقي، أزل التعليق عن `#define USE_EDGE_IMPULSE` وأدرج اسم مكتبتك المصدرة.
   *(بدون تفعيل Edge Impulse، يعمل الكود بوضع كاشف RMS للاهتزاز كاختبار فوري جاهز للتشغيل).*
4. ارفع الكود إلى **Arduino Nicla Voice**.

### 3. تشغيل بوابة ESP32 (BLE -> MQTT)
1. افتح [esp32_ble_mqtt_gateway.ino](firmware/esp32_ble_mqtt_gateway/esp32_ble_mqtt_gateway.ino).
2. ثبّت مكتبة `PubSubClient` من Library Manager.
3. عدّل بيانات Wi-Fi وعنوان خادم MQTT (`MQTT_BROKER`)، ثم ارفع الكود على **ESP32**.

### 4. تشغيل لوحة المراقبة (Python)
```bash
cd dashboard
pip install -r requirements.txt
python pdm_monitor.py --broker localhost --topic factory/motor01/pdm
```
سيعرض السكربت الحالة الحية للمحرك ويسجل جميع التنبيهات في ملف `pdm_events.csv`.
