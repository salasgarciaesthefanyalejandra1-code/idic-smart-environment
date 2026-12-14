"""Simulador de sensores IoT Smart Environment (temperatura, humedad y CO2) via MQTT."""

import argparse
from collections import deque
import json
import logging
import os
import random
import time

import paho.mqtt.client as mqtt

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("smart-env-simulator")


def generate_reading(location: str, device_id: str, alert_mode: bool = False) -> dict:
    """Genera una lectura realista o una anomalia controlada para pruebas."""
    if alert_mode:
        temp = round(random.uniform(32.0, 38.5), 2)
        hum = round(random.uniform(76.0, 88.0), 2)
        co2 = round(random.uniform(1150.0, 1650.0), 1)
    else:
        temp = round(random.uniform(20.5, 26.8), 2)
        hum = round(random.uniform(42.0, 64.0), 2)
        co2 = round(random.uniform(410.0, 780.0), 1)

    return {
        "device_id": device_id,
        "location": location,
        "temperature_c": temp,
        "humidity_pct": hum,
        "co2_ppm": co2,
    }


def run_simulator(
    mqtt_host: str,
    mqtt_port: int,
    interval: float,
    locations: list[str],
    alert_mode: bool,
    mqtt_user: str = "",
    mqtt_password: str = "",
) -> None:
    """Ejecuta el ciclo de publicacion MQTT con cola local ante desconexiones."""
    connected = {"flag": False}
    buffer: deque[tuple[str, str]] = deque(maxlen=200)

    def on_connect(client, userdata, flags, reason_code, properties=None):
        connected["flag"] = reason_code == 0
        if connected["flag"]:
            logger.info("Simulador conectado a Mosquitto (%s:%s)", mqtt_host, mqtt_port)
        else:
            logger.warning("Fallo conexion MQTT: %s", reason_code)

    def on_disconnect(client, userdata, disconnect_flags, reason_code, properties=None):
        connected["flag"] = False
        logger.warning("Desconectado de Mosquitto (code=%s). Guardando lecturas en buffer local.", reason_code)

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"smart-env-sim-{random.randint(1000, 9999)}",
    )
    if mqtt_user and mqtt_password:
        client.username_pw_set(mqtt_user, mqtt_password)

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.reconnect_delay_set(min_delay=1, max_delay=15)

    while True:
        try:
            client.connect(mqtt_host, mqtt_port, keepalive=60)
            client.loop_start()
            break
        except Exception as exc:
            logger.warning("Esperando al broker MQTT (%s:%s): %s", mqtt_host, mqtt_port, exc)
            time.sleep(3)

    cycle = 0
    try:
        while True:
            cycle += 1
            for idx, location in enumerate(locations, start=1):
                # En modo normal, cada 12 ciclos simula un pico breve en el primer sensor para dar dinamismo
                force_spike = alert_mode or (cycle % 12 == 0 and idx == 1)
                device_id = f"esp32-{location}"
                reading = generate_reading(location, device_id, alert_mode=force_spike)
                topic = f"campus/environment/{location}"
                payload = json.dumps(reading)

                if connected["flag"]:
                    while buffer:
                        old_topic, old_payload = buffer.popleft()
                        client.publish(old_topic, old_payload, qos=1)
                        logger.info("Reenviado mensaje en buffer -> %s", old_topic)

                    info = client.publish(topic, payload, qos=1)
                    if info.rc == mqtt.MQTT_ERR_SUCCESS:
                        logger.info("Publicado [%s]: %s", topic, payload)
                    else:
                        buffer.append((topic, payload))
                else:
                    buffer.append((topic, payload))
                    logger.info("Broker fuera de linea, mensaje en cola (%s en buffer)", len(buffer))

            time.sleep(interval)
    except KeyboardInterrupt:
        logger.info("Simulador detenido por el usuario.")
    finally:
        client.loop_stop()
        client.disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulador IoT Smart Environment")
    parser.add_argument("--host", default=os.getenv("MQTT_HOST", "mosquitto"))
    parser.add_argument("--port", type=int, default=int(os.getenv("MQTT_PORT", "1883")))
    parser.add_argument("--interval", type=float, default=float(os.getenv("SIM_INTERVAL_SECONDS", "5")))
    parser.add_argument(
        "--locations",
        default=os.getenv("SIM_LOCATIONS", "aula-101,aula-102,lab-redes,biblioteca"),
    )
    parser.add_argument(
        "--alert",
        action="store_true",
        default=os.getenv("SIM_ALERT_MODE", "false").lower() == "true",
        help="Fuerza valores de temperatura, humedad y CO2 por encima del umbral",
    )
    args = parser.parse_args()

    locations = [loc.strip() for loc in args.locations.split(",") if loc.strip()]
    run_simulator(
        mqtt_host=args.host,
        mqtt_port=args.port,
        interval=args.interval,
        locations=locations,
        alert_mode=args.alert,
        mqtt_user=os.getenv("MQTT_USER", "").strip(),
        mqtt_password=os.getenv("MQTT_PASSWORD", "").strip(),
    )


if __name__ == "__main__":
    main()
