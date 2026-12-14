#!/bin/sh
set -e

CONF_SRC="/mosquitto/config/mosquitto.conf"
CONF_RUN="/tmp/mosquitto.conf"
cp "$CONF_SRC" "$CONF_RUN"

if [ -n "$MQTT_USER" ] && [ -n "$MQTT_PASSWORD" ]; then
    echo "[mosquitto] Habilitando autenticacion para usuario: $MQTT_USER"
    touch /mosquitto/config/passwd
    mosquitto_passwd -b /mosquitto/config/passwd "$MQTT_USER" "$MQTT_PASSWORD"
    sed -i 's/allow_anonymous true/allow_anonymous false/' "$CONF_RUN"
    echo "password_file /mosquitto/config/passwd" >> "$CONF_RUN"
else
    echo "[mosquitto] Modo desarrollo (allow_anonymous true)"
fi

exec /usr/sbin/mosquitto -c "$CONF_RUN"
