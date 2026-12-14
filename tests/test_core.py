"""Pruebas unitarias para validar logica de negocio y contratos de Smart Environment."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))
sys.path.insert(0, str(ROOT / "services" / "processor"))
sys.path.insert(0, str(ROOT / "iot-simulator"))

from app.main import evaluate_anomalies  # noqa: E402
from simulator import generate_reading  # noqa: E402
from worker import detect_alerts, parse_and_validate_payload  # noqa: E402


def test_parse_and_validate_payload_normal():
    raw = b'{"device_id":"esp32-1","location":"aula-101","temperature_c":23.4,"humidity_pct":55.2,"co2_ppm":510}'
    parsed = parse_and_validate_payload(raw, "campus/environment/aula-101")
    assert parsed["device_id"] == "esp32-1"
    assert parsed["location"] == "aula-101"
    assert parsed["temperature_c"] == 23.4
    assert parsed["humidity_pct"] == 55.2
    assert parsed["co2_ppm"] == 510.0


def test_parse_uses_topic_fallback_location():
    raw = b'{"temperature_c":22.0,"humidity_pct":45.0}'
    parsed = parse_and_validate_payload(raw, "campus/environment/lab-redes")
    assert parsed["location"] == "lab-redes"
    assert parsed["co2_ppm"] == 420.0


def test_detect_alerts_normal_vs_anomaly():
    normal = {
        "device_id": "d1",
        "location": "aula-101",
        "temperature_c": 24.0,
        "humidity_pct": 50.0,
        "co2_ppm": 600.0,
    }
    assert detect_alerts(normal, temp_limit=30.0, hum_limit=75.0, co2_limit=1000.0) == []

    hot_reading = {
        "device_id": "d1",
        "location": "aula-101",
        "temperature_c": 36.0,
        "humidity_pct": 80.0,
        "co2_ppm": 1600.0,
    }
    alerts = detect_alerts(hot_reading, temp_limit=30.0, hum_limit=75.0, co2_limit=1000.0)
    assert len(alerts) == 3
    assert {a["alert_type"] for a in alerts} == {
        "HIGH_TEMPERATURE",
        "HIGH_HUMIDITY",
        "POOR_AIR_QUALITY",
    }
    temp_alert = next(a for a in alerts if a["alert_type"] == "HIGH_TEMPERATURE")
    assert temp_alert["severity"] == "CRITICAL"


def test_api_evaluate_anomalies_matches_thresholds():
    assert evaluate_anomalies(25.0, 50.0, 500.0, 30.0, 75.0, 1000.0) == []
    alerts = evaluate_anomalies(31.5, 60.0, 500.0, 30.0, 75.0, 1000.0)
    assert len(alerts) == 1
    assert alerts[0]["alert_type"] == "HIGH_TEMPERATURE"
    assert alerts[0]["severity"] == "WARNING"


def test_simulator_generates_valid_normal_and_alert_readings():
    normal = generate_reading("aula-101", "esp32-aula-101", alert_mode=False)
    assert 20.0 <= normal["temperature_c"] <= 27.0
    assert 40.0 <= normal["humidity_pct"] <= 65.0

    alert = generate_reading("aula-101", "esp32-aula-101", alert_mode=True)
    assert alert["temperature_c"] > 30.0
    assert alert["humidity_pct"] > 75.0
    assert alert["co2_ppm"] > 1000.0
