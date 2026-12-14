/*
 * Codigo opcional para ESP32 fisico con sensor DHT22 (Modulo 2 - Smart Environment)
 * Requiere librerias: WiFi, PubSubClient, DHT sensor library
 */

#include <WiFi.h>
#include <PubSubClient.h>
#include <DHT.h>

#define DHTPIN 4
#define DHTTYPE DHT22

const char* WIFI_SSID = "TU_RED_WIFI";
const char* WIFI_PASS = "TU_PASSWORD_WIFI";
const char* MQTT_HOST = "192.168.1.50"; // IP de tu VM1 o PC con Mosquitto
const int MQTT_PORT = 1883;
const char* DEVICE_ID = "esp32-aula-101";
const char* LOCATION = "aula-101";

WiFiClient espClient;
PubSubClient client(espClient);
DHT dht(DHTPIN, DHTTYPE);

void reconnectMQTT() {
  while (!client.connected()) {
    if (client.connect(DEVICE_ID)) {
      Serial.println("Conectado al broker MQTT");
    } else {
      delay(3000);
    }
  }
}

void setup() {
  Serial.begin(115200);
  dht.begin();
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
  }
  client.setServer(MQTT_HOST, MQTT_PORT);
}

void loop() {
  if (!client.connected()) {
    reconnectMQTT();
  }
  client.loop();

  float temp = dht.readTemperature();
  float hum = dht.readHumidity();

  if (!isnan(temp) && !isnan(hum)) {
    char payload[160];
    snprintf(
      payload,
      sizeof(payload),
      "{\"device_id\":\"%s\",\"location\":\"%s\",\"temperature_c\":%.2f,\"humidity_pct\":%.2f,\"co2_ppm\":450}",
      DEVICE_ID, LOCATION, temp, hum
    );
    client.publish("campus/environment/aula-101", payload);
    Serial.println(payload);
  }
  delay(5000);
}
