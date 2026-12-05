/*
 * Arduino Pro Nicla Voice - Predictive Maintenance Edge Node (BLE)
 * ----------------------------------------------------------------
 * عقدة صيانة تنبؤية تعمل على حافة الشبكة:
 * 1. تقرأ الاهتزازات من مستشعر BMI270 عبر معالج NDP120.
 * 2. تشغّل نموذج الذكاء الاصطناعي (Edge Impulse) أو كاشف الشذوذ RMS المدمج.
 * 3. تطبّق فلتر تكرار (Debouncing) لتجنب الإنذارات الكاذبة.
 * 4. ترسل الحالة والنتيجة عبر Bluetooth Low Energy (BLE).
 */

// مفعّل لاستخدام مكتبة Edge Impulse المدربة (Predictive_Maintenance_inferencing.zip)
// يمكنك التعليق على السطر التالي للرجوع إلى نموذج TinyML المدمج (tinyml_model.h)
#define USE_EDGE_IMPULSE

// يجب تضمين مكتبة Edge Impulse قبل NDP.h لأن Nicla_System/RGBled.h يعرف الماكرو T1, T2, T4
#ifdef USE_EDGE_IMPULSE
#include <Predictive_Maintenance_inferencing.h>
#endif

#include <ArduinoBLE.h>
#include <math.h>
#include "NDP.h"
#include "BMI270_Init.h"

// النموذج المدمج المدرب مسبقاً (FFT + 2-Layer MLP) يعمل افتراضياً إذا لم تُفعّل Edge Impulse
#ifndef USE_EDGE_IMPULSE
#define USE_BUILTIN_TINYML
#include "tinyml_model.h"
#endif

// إعدادات أخذ العينات والنافذة الزمنية
#define SAMPLE_RATE_HZ 800
#define SAMPLE_INTERVAL_US (1000000UL / SAMPLE_RATE_HZ)
#define WINDOW_SAMPLES 400 // نافذة نصف ثانية (500ms @ 800Hz -> 400 عينة × 3 محاور)
#define ACC_LSB_TO_MS2 (9.80665f / 16384.0f)

// إعدادات فلتر الإنذار لتقليل الإنذارات الكاذبة
#define ANOMALY_THRESHOLD 0.50f
#define RMS_WARNING_MS2 12.50f   // عتبة الاهتزاز التحذيرية في الوضع الافتراضي
#define RMS_FAULT_MS2   16.00f   // عتبة الاهتزاز الحرجة في الوضع الافتراضي
#define CONSECUTIVE_FAULT_THRESHOLD 3

// معرفات خدمة BLE
#define DEVICE_NAME "Nicla_Motor_01"
BLEService pdmService("19B10000-E8F2-537E-4F6C-D104768A1214");
BLEStringCharacteristic statusChar(
    "19B10001-E8F2-537E-4F6C-D104768A1214",
    BLERead | BLENotify,
    48
);

float feature_buffer[WINDOW_SAMPLES * 3];
uint16_t sample_idx = 0;
uint8_t consecutive_faults = 0;
unsigned long last_sample_us = 0;

void initBMI270() {
  uint8_t __attribute__((aligned(4))) sensor_data[16];
  int retry_sensor_init = 0;

  do {
    // 1st read places BMI270 in SPI mode, 2nd read is real read
    NDP.sensorBMI270Read(0x00, 1, sensor_data);
    NDP.sensorBMI270Read(0x00, 1, sensor_data);

    // Soft reset
    NDP.sensorBMI270Write(0x7E, 0xB6);
    delay(20);

    // Back to SPI mode after software reset
    NDP.sensorBMI270Read(0x00, 1, sensor_data);
    NDP.sensorBMI270Read(0x00, 1, sensor_data);
    NDP.sensorBMI270Read(0x21, 1, sensor_data);

    // Disable PWR_CONF.adv_power_save
    NDP.sensorBMI270Write(0x7C, 0x00);
    delay(20);

    // Prepare config load INIT_CTRL = 0x00
    NDP.sensorBMI270Write(0x59, 0x00);
    delay(200);

    // Burst write BMI270 config file
    NDP.sensorBMI270Write(0x5E, sizeof(bmi270_maximum_fifo_config_file), (uint8_t*)bmi270_maximum_fifo_config_file);
    NDP.sensorBMI270Write(0x59, 0x01);
    delay(200);

    NDP.sensorBMI270Read(0x21, 1, sensor_data);
    retry_sensor_init = (sensor_data[0] != 0x01) ? 1 : 0;
  } while (retry_sensor_init);

  // Normal power mode: enable accelerometer & gyro, ODR = 800Hz (0xAB), +/-2g (0x00)
  NDP.sensorBMI270Write(0x7D, 0x0E);
  NDP.sensorBMI270Write(0x40, 0xAB);
  NDP.sensorBMI270Write(0x41, 0x00);
  NDP.sensorBMI270Write(0x7C, 0x02);
}

float computeVibrationRMS(const float* buf, uint16_t count) {
  double sum_sq = 0.0;
  for (uint16_t i = 0; i < count; i++) {
    float x = buf[i * 3 + 0];
    float y = buf[i * 3 + 1];
    float z = buf[i * 3 + 2];
    float mag = sqrtf(x * x + y * y + z * z);
    // طرح الجاذبية الأرضية التقريبية لعزل الاهتزاز الديناميكي
    float dyn = fabsf(mag - 9.80665f);
    sum_sq += (double)(dyn * dyn);
  }
  return sqrtf((float)(sum_sq / count));
}

void publishStatus(const String& state, float score) {
  // الصيغة: STATE|SCORE (مثال: NORMAL|0.12 أو FAULT|0.87)
  String payload = state + "|" + String(score, 2);
  Serial.println("[PDM] " + payload);
  if (BLE.connected()) {
    statusChar.writeValue(payload);
  }
}

void runPredictiveInference() {
#ifdef USE_EDGE_IMPULSE
  signal_t signal;
  int err = numpy::signal_from_buffer(feature_buffer, WINDOW_SAMPLES * 3, &signal);
  if (err != 0) {
    return;
  }

  ei_impulse_result_t result = {0};
  EI_IMPULSE_ERROR res = run_classifier(&signal, &result, false);
  if (res != EI_IMPULSE_OK) {
    return;
  }

  // البحث عن الفئة الأعلى احتمالاً
  String top_label = "NORMAL";
  float top_val = 0.0f;
  for (size_t ix = 0; ix < EI_CLASSIFIER_LABEL_COUNT; ix++) {
    if (result.classification[ix].value > top_val) {
      top_val = result.classification[ix].value;
      top_label = String(result.classification[ix].label);
    }
  }

  bool is_fault = (result.anomaly > ANOMALY_THRESHOLD) ||
                  (top_label != "Normal" && top_label != "Idle" && top_val > 0.70f);

  if (is_fault) {
    consecutive_faults++;
  } else {
    consecutive_faults = 0;
  }

  if (consecutive_faults >= CONSECUTIVE_FAULT_THRESHOLD) {
    publishStatus("FAULT:" + top_label, result.anomaly);
  } else if (is_fault) {
    publishStatus("WARN:" + top_label, result.anomaly);
  } else {
    publishStatus("OK:" + top_label, result.anomaly);
  }
#elif defined(USE_BUILTIN_TINYML)
  // تشغيل نموذج TinyML المدرب (FFT + 2-Layer MLP)
  int pred_class = 0;
  float confidence = 0.0f;
  tinyml_predict(feature_buffer, WINDOW_SAMPLES, &pred_class, &confidence);

  String label = String(TINYML_LABELS[pred_class]);
  bool is_fault = (pred_class != 0) && (confidence >= 0.60f);

  if (is_fault) {
    consecutive_faults++;
  } else {
    consecutive_faults = 0;
  }

  if (consecutive_faults >= CONSECUTIVE_FAULT_THRESHOLD) {
    publishStatus("FAULT:" + label, confidence);
  } else if (is_fault) {
    publishStatus("WARN:" + label, confidence);
  } else {
    publishStatus("OK:" + label, confidence);
  }
#else
  // الوضع الافتراضي الجاهز للاختبار الفوري (Dynamic RMS Vibration Monitor)
  float rms = computeVibrationRMS(feature_buffer, WINDOW_SAMPLES);

  if (rms >= RMS_FAULT_MS2) {
    consecutive_faults++;
    if (consecutive_faults >= CONSECUTIVE_FAULT_THRESHOLD) {
      publishStatus("FAULT:HIGH_VIB", rms);
    } else {
      publishStatus("WARN:HIGH_VIB", rms);
    }
  } else if (rms >= RMS_WARNING_MS2) {
    consecutive_faults = 0;
    publishStatus("WARN:ELEVATED_VIB", rms);
  } else {
    consecutive_faults = 0;
    publishStatus("OK:NORMAL", rms);
  }
#endif
}

void setup() {
  Serial.begin(115200);
  delay(500);

  nicla::begin();
  nicla::disableLDO();

  if (!NDP.begin("mcu_fw_120_v91.synpkg")) {
    Serial.println("ERR: NDP.begin() failed");
    while (1) delay(100);
  }
  NDP.load("dsp_firmware_v91.synpkg");
  NDP.load("alexa_334_NDP120_B0_v11_v91.synpkg");
  NDP.interrupts();

  initBMI270();

  if (!BLE.begin()) {
    Serial.println("ERR: BLE.begin() failed");
    while (1) delay(100);
  }

  BLE.setLocalName(DEVICE_NAME);
  BLE.setDeviceName(DEVICE_NAME);
  BLE.setAdvertisedService(pdmService);
  pdmService.addCharacteristic(statusChar);
  BLE.addService(pdmService);
  statusChar.writeValue("OK:BOOT|0.00");
  BLE.advertise();

  Serial.println("Nicla Voice PDM Node Ready & Advertising via BLE...");
  last_sample_us = micros();
}

void loop() {
  BLE.poll();

  unsigned long now = micros();
  if (now - last_sample_us < SAMPLE_INTERVAL_US) {
    return;
  }
  last_sample_us += SAMPLE_INTERVAL_US;

  uint8_t __attribute__((aligned(4))) sensor_data[16];
  if (NDP.sensorBMI270Read(0x0C, 16, &sensor_data[0]) != 0) {
    return;
  }

  int16_t raw_x = (int16_t)(sensor_data[0] | (sensor_data[1] << 8));
  int16_t raw_y = (int16_t)(sensor_data[2] | (sensor_data[3] << 8));
  int16_t raw_z = (int16_t)(sensor_data[4] | (sensor_data[5] << 8));

  feature_buffer[sample_idx * 3 + 0] = raw_x * ACC_LSB_TO_MS2;
  feature_buffer[sample_idx * 3 + 1] = raw_y * ACC_LSB_TO_MS2;
  feature_buffer[sample_idx * 3 + 2] = raw_z * ACC_LSB_TO_MS2;
  sample_idx++;

  if (sample_idx >= WINDOW_SAMPLES) {
    sample_idx = 0;
    runPredictiveInference();
  }
}
