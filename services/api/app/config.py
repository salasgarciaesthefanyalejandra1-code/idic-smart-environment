"""Configuracion centralizada del servicio API REST."""

import os


def get_float_env(name: str, default: float) -> float:
    """Lee una variable de entorno flotante con respaldo seguro."""
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    return float(raw)


DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
DB_HOST = os.getenv("DB_HOST", "postgres")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("POSTGRES_DB", "smart_environment")
DB_USER = os.getenv("POSTGRES_USER", "idic_user")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD", "idic_secure_pass")

API_KEY = os.getenv("API_KEY", "").strip()
TEMP_ALERT_THRESHOLD = get_float_env("TEMP_ALERT_THRESHOLD", 30.0)
HUMIDITY_HIGH_THRESHOLD = get_float_env("HUMIDITY_HIGH_THRESHOLD", 75.0)
CO2_ALERT_THRESHOLD = get_float_env("CO2_ALERT_THRESHOLD", 1000.0)
INSTANCE_NAME = os.getenv("HOSTNAME", "api-local")
