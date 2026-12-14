"""Microservicio procesador MQTT -> PostgreSQL + Prometheus + Cloud Sync."""

import json
import logging
import os
import signal
import sys
import time
from typing import Any

import paho.mqtt.client as mqtt
from prometheus_client import Counter, Gauge, start_http_server
import psycopg
import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("smart-env-processor")

DB_HOST = os.getenv("DB_HOST", "postgres")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("POSTGRES_DB", "smart_environment")
DB_USER = os.getenv("POSTGRES_USER", "idic_user")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD", "idic_secure_pass")

MQTT_HOST = os.getenv("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "campus/environment/#")
MQTT_USER = os.getenv("MQTT_USER", "").strip()
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD", "").strip()

TEMP_THRESHOLD = float(os.getenv("TEMP_ALERT_THRESHOLD", "30.0"))
HUM_THRESHOLD = float(os.getenv("HUMIDITY_HIGH_THRESHOLD", "75.0"))
CO2_THRESHOLD = float(os.getenv("CO2_ALERT_THRESHOLD", "1000.0"))

CLOUD_SYNC_URL = os.getenv("CLOUD_SYNC_URL", "").strip()
API_KEY = os.getenv("API_KEY", "").strip()
METRICS_PORT = int(os.getenv("METRICS_PORT", "8001"))

MESSAGES_PROCESSED = Counter(
    "smart_env_mqtt_messages_total",
    "Total de mensajes MQTT procesados",
    ["location", "status"],
)
ALERTS_TRIGGERED = Counter(
    "smart_env_alerts_triggered_total",
    "Total de alertas ambientales generadas",
    ["location", "alert_type"],
)
CURRENT_TEMP = Gauge(
    "smart_env_temperature_celsius",
    "Ultima temperatura registrada por ubicacion",
    ["location", "device_id"],
)
CURRENT_HUMIDITY = Gauge(
    "smart_env_humidity_percent",
    "Ultima humedad registrada por ubicacion",
    ["location", "device_id"],
)
CURRENT_CO2 = Gauge(
    "smart_env_co2_ppm",
    "Ultimo nivel de CO2 registrado por ubicacion",
    ["location", "device_id"],
)


def parse_and_validate_payload(raw_payload: bytes, topic: str) -> dict[str, Any]:
    """Parsea y valida un mensaje JSON ambiental proveniente de MQTT."""
    data = json.loads(raw_payload.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("El payload JSON debe ser un objeto")

    topic_parts = topic.split("/")
    fallback_location = topic_parts[-1] if len(topic_parts) >= 3 else "general"

    device_id = str(data.get("device_id", "esp32-sim")).strip()[:64]
    location = str(data.get("location", fallback_location)).strip()[:64]
    temperature_c = float(data["temperature_c"])
    humidity_pct = float(data["humidity_pct"])
    co2_ppm = float(data.get("co2_ppm", 420.0))

    if not (-40.0 <= temperature_c <= 120.0):
        raise ValueError(f"Temperatura fuera de rango: {temperature_c}")
    if not (0.0 <= humidity_pct <= 100.0):
        raise ValueError(f"Humedad fuera de rango: {humidity_pct}")
    if not (250.0 <= co2_ppm <= 10000.0):
        raise ValueError(f"CO2 fuera de rango: {co2_ppm}")

    return {
        "device_id": device_id,
        "location": location,
        "temperature_c": round(temperature_c, 2),
        "humidity_pct": round(humidity_pct, 2),
        "co2_ppm": round(co2_ppm, 2),
    }


def detect_alerts(
    reading: dict[str, Any],
    temp_limit: float = TEMP_THRESHOLD,
    hum_limit: float = HUM_THRESHOLD,
    co2_limit: float = CO2_THRESHOLD,
) -> list[dict[str, Any]]:
    """Evalua umbrales ambientales y devuelve alertas detectadas."""
    alerts: list[dict[str, Any]] = []
    temp = reading["temperature_c"]
    hum = reading["humidity_pct"]
    co2 = reading["co2_ppm"]

    if temp > temp_limit:
        alerts.append(
            {
                "alert_type": "HIGH_TEMPERATURE",
                "severity": "CRITICAL" if temp >= temp_limit + 5 else "WARNING",
                "metric_value": temp,
                "threshold_value": temp_limit,
                "message": f"Temperatura elevada en {reading['location']}: {temp:.1f} C",
            }
        )
    if hum > hum_limit:
        alerts.append(
            {
                "alert_type": "HIGH_HUMIDITY",
                "severity": "WARNING",
                "metric_value": hum,
                "threshold_value": hum_limit,
                "message": f"Humedad elevada en {reading['location']}: {hum:.1f}%",
            }
        )
    if co2 > co2_limit:
        alerts.append(
            {
                "alert_type": "POOR_AIR_QUALITY",
                "severity": "CRITICAL" if co2 >= co2_limit + 500 else "WARNING",
                "metric_value": co2,
                "threshold_value": co2_limit,
                "message": f"CO2 elevado en {reading['location']}: {co2:.0f} ppm",
            }
        )
    return alerts


def persist_reading(reading: dict[str, Any], alerts: list[dict[str, Any]]) -> int:
    """Inserta la lectura y alertas asociadas en PostgreSQL."""
    dsn = (
        f"host={DB_HOST} port={DB_PORT} dbname={DB_NAME} "
        f"user={DB_USER} password={DB_PASSWORD}"
    )
    is_anomaly = len(alerts) > 0
    with psycopg.connect(dsn, connect_timeout=5) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO sensor_readings
                    (device_id, location, temperature_c, humidity_pct, co2_ppm, is_anomaly)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id;
                """,
                (
                    reading["device_id"],
                    reading["location"],
                    reading["temperature_c"],
                    reading["humidity_pct"],
                    reading["co2_ppm"],
                    is_anomaly,
                ),
            )
            reading_id = cur.fetchone()[0]

            for alert in alerts:
                cur.execute(
                    """
                    INSERT INTO alerts
                        (reading_id, device_id, location, alert_type, severity,
                         metric_value, threshold_value, message)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                    """,
                    (
                        reading_id,
                        reading["device_id"],
                        reading["location"],
                        alert["alert_type"],
                        alert["severity"],
                        alert["metric_value"],
                        alert["threshold_value"],
                        alert["message"],
                    ),
                )
        conn.commit()
    return reading_id


def forward_to_cloud(reading: dict[str, Any]) -> None:
    """Reenvia la lectura al endpoint Cloud configurado sin bloquear el flujo local."""
    if not CLOUD_SYNC_URL:
        return
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["X-API-Key"] = API_KEY
    target = f"{CLOUD_SYNC_URL.rstrip('/')}/api/readings"
    try:
        resp = requests.post(target, json=reading, headers=headers, timeout=3)
        if resp.status_code >= 400:
            logger.warning("Cloud sync respondio HTTP %s", resp.status_code)
    except requests.RequestException as exc:
        logger.warning("No se pudo sincronizar con Cloud (%s): %s", target, exc)


def on_connect(client, userdata, flags, reason_code, properties=None):
    if reason_code == 0:
        logger.info("Conectado a Mosquitto (%s:%s), suscribiendo a %s", MQTT_HOST, MQTT_PORT, MQTT_TOPIC)
        client.subscribe(MQTT_TOPIC, qos=1)
    else:
        logger.error("Fallo conexion MQTT, codigo=%s", reason_code)


def on_message(client, userdata, msg):
    location_label = "unknown"
    try:
        reading = parse_and_validate_payload(msg.payload, msg.topic)
        location_label = reading["location"]
        alerts = detect_alerts(reading)
        reading_id = persist_reading(reading, alerts)

        CURRENT_TEMP.labels(location=reading["location"], device_id=reading["device_id"]).set(
            reading["temperature_c"]
        )
        CURRENT_HUMIDITY.labels(location=reading["location"], device_id=reading["device_id"]).set(
            reading["humidity_pct"]
        )
        CURRENT_CO2.labels(location=reading["location"], device_id=reading["device_id"]).set(
            reading["co2_ppm"]
        )
        MESSAGES_PROCESSED.labels(location=location_label, status="ok").inc()

        for alert in alerts:
            ALERTS_TRIGGERED.labels(
                location=reading["location"], alert_type=alert["alert_type"]
            ).inc()
            logger.warning("[ALERTA %s] %s", alert["severity"], alert["message"])

        logger.info(
            "Lectura #%s guardada: %s (%s) -> %.1f C, %.1f%%, %.0f ppm",
            reading_id,
            reading["location"],
            reading["device_id"],
            reading["temperature_c"],
            reading["humidity_pct"],
            reading["co2_ppm"],
        )
        forward_to_cloud(reading)
    except Exception as exc:
        MESSAGES_PROCESSED.labels(location=location_label, status="error").inc()
        logger.exception("Error procesando mensaje MQTT en %s: %s", msg.topic, exc)


def main() -> None:
    start_http_server(METRICS_PORT)
    logger.info("Servidor de metricas Prometheus activo en puerto %s", METRICS_PORT)

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id="idic-smart-env-processor",
    )
    if MQTT_USER and MQTT_PASSWORD:
        client.username_pw_set(MQTT_USER, MQTT_PASSWORD)

    client.on_connect = on_connect
    client.on_message = on_message
    client.reconnect_delay_set(min_delay=1, max_delay=30)

    def handle_shutdown(signum, frame):
        logger.info("Deteniendo procesador MQTT...")
        client.disconnect()
        sys.exit(0)

    signal.signal(signal.SIGTERM, handle_shutdown)
    signal.signal(signal.SIGINT, handle_shutdown)

    while True:
        try:
            client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
            client.loop_forever()
        except Exception as exc:
            logger.error("Error de conexion con broker MQTT (%s:%s): %s. Reintentando en 5s...", MQTT_HOST, MQTT_PORT, exc)
            time.sleep(5)


if __name__ == "__main__":
    main()
