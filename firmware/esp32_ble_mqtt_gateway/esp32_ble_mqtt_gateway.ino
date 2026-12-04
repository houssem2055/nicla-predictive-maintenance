/*
 * ESP32 IIoT Gateway: BLE (Nicla Voice) -> Wi-Fi / MQTT
 * -----------------------------------------------------
 * يبحث عن عقدة Arduino Nicla Voice عبر البلوتوث (BLE)،
 * ويشترك في إشعارات الحالة، ثم ينشرها بصيغة JSON إلى خادم MQTT.
 */

#include <WiFi.h>
#include <PubSubClient.h>
#include <BLEDevice.h>

// إعدادات شبكة Wi-Fi
const char* WIFI_SSID     = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

// إعدادات خادم MQTT
const char* MQTT_BROKER = "192.168.1.100";
const int   MQTT_PORT   = 1883;
const char* MQTT_TOPIC  = "factory/motor01/pdm";

// معرفات خدمة BLE المطابقة لكود Nicla Voice
static BLEUUID serviceUUID("19B10000-E8F2-537E-4F6C-D104768A1214");
static BLEUUID charUUID("19B10001-E8F2-537E-4F6C-D104768A1214");

WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);

static boolean doConnect = false;
static boolean connected = false;
static boolean doScan = false;
static BLERemoteCharacteristic* pRemoteCharacteristic = nullptr;
static BLEAdvertisedDevice* myDevice = nullptr;

void publishJsonToMqtt(const String& rawPayload) {
  // تحليل الرسالة القادمة من Nicla: STATE|SCORE
  int sep = rawPayload.indexOf('|');
  String state = (sep > 0) ? rawPayload.substring(0, sep) : rawPayload;
  String score = (sep > 0) ? rawPayload.substring(sep + 1) : "0.00";

  String json = "{\"device\":\"Nicla_Motor_01\",\"status\":\"" + state +
                "\",\"score\":" + score + "}";

  if (mqttClient.connected()) {
    mqttClient.publish(MQTT_TOPIC, json.c_str());
    Serial.println("[MQTT] Published: " + json);
  }
}

static void notifyCallback(
    BLERemoteCharacteristic* pBLERemoteCharacteristic,
    uint8_t* pData,
    size_t length,
    bool isNotify) {
  String msg = "";
  for (size_t i = 0; i < length; i++) {
    msg += (char)pData[i];
  }
  Serial.println("[BLE] Notify: " + msg);
  publishJsonToMqtt(msg);
}

class MyClientCallback : public BLEClientCallbacks {
  void onConnect(BLEClient* pclient) override {}
  void onDisconnect(BLEClient* pclient) override {
    connected = false;
    doScan = true;
    Serial.println("[BLE] Disconnected from Nicla Voice");
  }
};

class MyAdvertisedDeviceCallbacks : public BLEAdvertisedDeviceCallbacks {
  void onResult(BLEAdvertisedDevice advertisedDevice) override {
    if (advertisedDevice.haveServiceUUID() &&
        advertisedDevice.isAdvertisingService(serviceUUID)) {
      BLEDevice::getScan()->stop();
      myDevice = new BLEAdvertisedDevice(advertisedDevice);
      doConnect = true;
      doScan = false;
    }
  }
};

bool connectToServer() {
  Serial.print("[BLE] Connecting to ");
  Serial.println(myDevice->getAddress().toString().c_str());

  BLEClient* pClient = BLEDevice::createClient();
  pClient->setClientCallbacks(new MyClientCallback());
  pClient->connect(myDevice);

  BLERemoteService* pRemoteService = pClient->getService(serviceUUID);
  if (pRemoteService == nullptr) {
    pClient->disconnect();
    return false;
  }

  pRemoteCharacteristic = pRemoteService->getCharacteristic(charUUID);
  if (pRemoteCharacteristic == nullptr) {
    pClient->disconnect();
    return false;
  }

  if (pRemoteCharacteristic->canNotify()) {
    pRemoteCharacteristic->registerForNotify(notifyCallback);
  }

  connected = true;
  Serial.println("[BLE] Connected & Subscribed!");
  return true;
}

void ensureConnections() {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.print("[WiFi] Connecting...");
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    while (WiFi.status() != WL_CONNECTED) {
      delay(500);
      Serial.print(".");
    }
    Serial.println(" Connected!");
  }

  if (!mqttClient.connected()) {
    while (!mqttClient.connected()) {
      Serial.print("[MQTT] Connecting...");
      if (mqttClient.connect("ESP32_PDM_Gateway")) {
        Serial.println(" Connected!");
      } else {
        delay(2000);
      }
    }
  }
}

void setup() {
  Serial.begin(115200);
  ensureConnections();
  mqttClient.setServer(MQTT_BROKER, MQTT_PORT);

  BLEDevice::init("");
  BLEScan* pBLEScan = BLEDevice::getScan();
  pBLEScan->setAdvertisedDeviceCallbacks(new MyAdvertisedDeviceCallbacks());
  pBLEScan->setInterval(1349);
  pBLEScan->setWindow(449);
  pBLEScan->setActiveScan(true);
  pBLEScan->start(5, false);
}

void loop() {
  ensureConnections();
  mqttClient.loop();

  if (doConnect) {
    if (!connectToServer()) {
      doScan = true;
    }
    doConnect = false;
  }

  if (doScan && !connected) {
    BLEDevice::getScan()->start(5, false);
  }

  delay(50);
}
