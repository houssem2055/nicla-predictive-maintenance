/*
 * Arduino Pro Nicla Voice - Vibration Data Collector for Edge Impulse
 * -------------------------------------------------------------------
 * يقرأ بيانات التسارع ثلاثي المحاور (BMI270) عبر معالج Syntiant NDP120
 * ويرسلها عبر المنفذ التسلسلي بصيغة متوافقة مع edge-impulse-data-forwarder.
 *
 * ملاحظة: انسخ ملف BMI270_Init.h من مثال (File -> Examples -> NDP -> SensorTest)
 * إلى هذا المجلد إذا تطلب إصدار الحزمة ذلك.
 */

#include "NDP.h"
#include "BMI270_Init.h"

#define SAMPLE_RATE_HZ 800
#define SAMPLE_INTERVAL_US (1000000UL / SAMPLE_RATE_HZ)

// معامل التحويل التقريبي عند مدى ±2g (16384 LSB/g) إلى m/s^2
#define ACC_LSB_TO_MS2 (9.80665f / 16384.0f)

#define CHECK_STATUS(s)                                   \
  do {                                                    \
    if (s) {                                              \
      Serial.print("NDP/BMI270 error at line ");          \
      Serial.println(__LINE__);                           \
      while (1) {                                         \
        delay(100);                                       \
      }                                                   \
    }                                                     \
  } while (0)

unsigned long last_sample_us = 0;

void initBMI270() {
  uint8_t __attribute__((aligned(4))) chip_id[4] = {0};
  int s = NDP.sensorBMI270Read(0x00, 1, chip_id);
  CHECK_STATUS(s);

  // Soft reset
  s = NDP.sensorBMI270Write(0x7E, 0xB6);
  CHECK_STATUS(s);
  delay(20);
}

void setup() {
  Serial.begin(115200);
  while (!Serial) {
    delay(10);
  }

  int s = NDP.begin("mcu_fw_120_v91.synpkg");
  CHECK_STATUS(s);

  initBMI270();
  last_sample_us = micros();
}

void loop() {
  unsigned long now = micros();
  if (now - last_sample_us < SAMPLE_INTERVAL_US) {
    return;
  }
  last_sample_us += SAMPLE_INTERVAL_US;

  uint8_t __attribute__((aligned(4))) sensor_data[16];
  int s = NDP.sensorBMI270Read(0x0C, 16, &sensor_data[0]);
  if (s != 0) {
    return;
  }

  int16_t raw_x = (int16_t)(sensor_data[0] | (sensor_data[1] << 8));
  int16_t raw_y = (int16_t)(sensor_data[2] | (sensor_data[3] << 8));
  int16_t raw_z = (int16_t)(sensor_data[4] | (sensor_data[5] << 8));

  float ax = raw_x * ACC_LSB_TO_MS2;
  float ay = raw_y * ACC_LSB_TO_MS2;
  float az = raw_z * ACC_LSB_TO_MS2;

  // صيغة متوافقة مع edge-impulse-data-forwarder
  Serial.print(ax, 4);
  Serial.print(",");
  Serial.print(ay, 4);
  Serial.print(",");
  Serial.println(az, 4);
}
