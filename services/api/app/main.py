"""API REST para el modulo Smart Environment (IDIC Smart Campus)."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging
import time
from typing import Any, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

from . import config
from .db import get_connection

logger = logging.getLogger("smart-env-api")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sensor_readings (
    id SERIAL PRIMARY KEY,
    device_id VARCHAR(64) NOT NULL,
    location VARCHAR(64) NOT NULL,
    temperature_c NUMERIC(5, 2) NOT NULL,
    humidity_pct NUMERIC(5, 2) NOT NULL,
    co2_ppm NUMERIC(7, 2) NOT NULL DEFAULT 420.00,
    is_anomaly BOOLEAN NOT NULL DEFAULT FALSE,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS alerts (
    id SERIAL PRIMARY KEY,
    reading_id INTEGER REFERENCES sensor_readings(id) ON DELETE SET NULL,
    device_id VARCHAR(64) NOT NULL,
    location VARCHAR(64) NOT NULL,
    alert_type VARCHAR(48) NOT NULL,
    severity VARCHAR(16) NOT NULL DEFAULT 'WARNING',
    metric_value NUMERIC(7, 2) NOT NULL,
    threshold_value NUMERIC(7, 2) NOT NULL,
    message TEXT NOT NULL,
    resolved BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""


def init_db_schema() -> None:
    """Crea tablas si no existen (util en despliegues Cloud como Render/Supabase)."""
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(SCHEMA_SQL)
            conn.commit()
    except Exception as exc:
        logger.warning("No se pudo inicializar esquema al arrancar: %s", exc)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db_schema()
    yield


app = FastAPI(
    title="IDIC Smart Environment API",
    description="API REST para monitoreo ambiental de Smart Campus (Modulo 2)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

HTTP_REQUESTS = Counter(
    "smart_env_api_requests_total",
    "Total de peticiones HTTP procesadas por la API",
    ["method", "endpoint", "status"],
)
HTTP_LATENCY = Histogram(
    "smart_env_api_request_duration_seconds",
    "Latencia de peticiones HTTP de la API",
    ["endpoint"],
)


class SensorReadingIn(BaseModel):
    """Esquema de entrada para registrar una lectura ambiental."""

    device_id: str = Field(..., min_length=1, max_length=64)
    location: str = Field(..., min_length=1, max_length=64)
    temperature_c: float = Field(..., ge=-40.0, le=120.0)
    humidity_pct: float = Field(..., ge=0.0, le=100.0)
    co2_ppm: float = Field(default=420.0, ge=250.0, le=10000.0)


def evaluate_anomalies(
    temperature_c: float,
    humidity_pct: float,
    co2_ppm: float,
    temp_threshold: float = config.TEMP_ALERT_THRESHOLD,
    hum_threshold: float = config.HUMIDITY_HIGH_THRESHOLD,
    co2_threshold: float = config.CO2_ALERT_THRESHOLD,
) -> list[dict[str, Any]]:
    """Evalua una lectura contra umbrales y devuelve la lista de alertas detectadas."""
    alerts: list[dict[str, Any]] = []
    if temperature_c > temp_threshold:
        alerts.append(
            {
                "alert_type": "HIGH_TEMPERATURE",
                "severity": "CRITICAL" if temperature_c >= temp_threshold + 5 else "WARNING",
                "metric_value": temperature_c,
                "threshold_value": temp_threshold,
                "message": (
                    f"Temperatura elevada ({temperature_c:.1f} C > {temp_threshold:.1f} C)"
                ),
            }
        )
    if humidity_pct > hum_threshold:
        alerts.append(
            {
                "alert_type": "HIGH_HUMIDITY",
                "severity": "WARNING",
                "metric_value": humidity_pct,
                "threshold_value": hum_threshold,
                "message": (
                    f"Humedad elevada ({humidity_pct:.1f}% > {hum_threshold:.1f}%)"
                ),
            }
        )
    if co2_ppm > co2_threshold:
        alerts.append(
            {
                "alert_type": "POOR_AIR_QUALITY",
                "severity": "CRITICAL" if co2_ppm >= co2_threshold + 500 else "WARNING",
                "metric_value": co2_ppm,
                "threshold_value": co2_threshold,
                "message": (
                    f"CO2 elevado ({co2_ppm:.0f} ppm > {co2_threshold:.0f} ppm)"
                ),
            }
        )
    return alerts


def verify_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    """Valida X-API-Key en operaciones de escritura cuando API_KEY esta configurada."""
    if config.API_KEY and x_api_key != config.API_KEY:
        raise HTTPException(status_code=401, detail="API key invalida o ausente")


@app.middleware("http")
async def track_metrics(request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    endpoint = request.url.path
    HTTP_REQUESTS.labels(
        method=request.method,
        endpoint=endpoint,
        status=str(response.status_code),
    ).inc()
    HTTP_LATENCY.labels(endpoint=endpoint).observe(elapsed)
    response.headers["X-Handled-By"] = config.INSTANCE_NAME
    return response


@app.get("/")
def root_info() -> dict[str, Any]:
    """Punto de entrada informativo para despliegues Cloud."""
    return {
        "service": "IDIC Smart Environment API",
        "module": "Smart Campus - Modulo 2",
        "status": "running",
        "endpoints": ["/health", "/api/stats", "/api/readings", "/api/alerts", "/docs"],
    }


@app.get("/health")
def health_check() -> dict[str, Any]:
    """Verifica el estado de la API y su conectividad con PostgreSQL."""
    db_ok = False
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                cur.fetchone()
        db_ok = True
    except Exception:
        db_ok = False

    status = "healthy" if db_ok else "degraded"
    return {
        "status": status,
        "service": "smart-environment-api",
        "instance": config.INSTANCE_NAME,
        "database": "connected" if db_ok else "disconnected",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/metrics")
def prometheus_metrics() -> Response:
    """Expone metricas en formato Prometheus."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/api/readings")
def list_readings(
    location: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=500),
) -> dict[str, Any]:
    """Obtiene las lecturas ambientales mas recientes."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            if location:
                cur.execute(
                    """
                    SELECT id, device_id, location, temperature_c::float,
                           humidity_pct::float, co2_ppm::float, is_anomaly, recorded_at
                    FROM sensor_readings
                    WHERE location = %s
                    ORDER BY recorded_at DESC
                    LIMIT %s;
                    """,
                    (location, limit),
                )
            else:
                cur.execute(
                    """
                    SELECT id, device_id, location, temperature_c::float,
                           humidity_pct::float, co2_ppm::float, is_anomaly, recorded_at
                    FROM sensor_readings
                    ORDER BY recorded_at DESC
                    LIMIT %s;
                    """,
                    (limit,),
                )
            rows = cur.fetchall()
    return {"instance": config.INSTANCE_NAME, "count": len(rows), "items": rows}


@app.post("/api/readings", status_code=201, dependencies=[Depends(verify_api_key)])
def create_reading(payload: SensorReadingIn) -> dict[str, Any]:
    """Registra manualmente o desde Cloud/HTTP una lectura ambiental."""
    detected_alerts = evaluate_anomalies(
        payload.temperature_c,
        payload.humidity_pct,
        payload.co2_ppm,
    )
    is_anomaly = len(detected_alerts) > 0

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO sensor_readings
                    (device_id, location, temperature_c, humidity_pct, co2_ppm, is_anomaly)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id, recorded_at;
                """,
                (
                    payload.device_id,
                    payload.location,
                    payload.temperature_c,
                    payload.humidity_pct,
                    payload.co2_ppm,
                    is_anomaly,
                ),
            )
            inserted = cur.fetchone()
            reading_id = inserted["id"]

            for alert in detected_alerts:
                cur.execute(
                    """
                    INSERT INTO alerts
                        (reading_id, device_id, location, alert_type, severity,
                         metric_value, threshold_value, message)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                    """,
                    (
                        reading_id,
                        payload.device_id,
                        payload.location,
                        alert["alert_type"],
                        alert["severity"],
                        alert["metric_value"],
                        alert["threshold_value"],
                        alert["message"],
                    ),
                )
        conn.commit()

    return {
        "id": reading_id,
        "recorded_at": inserted["recorded_at"],
        "is_anomaly": is_anomaly,
        "alerts_created": len(detected_alerts),
    }


@app.get("/api/alerts")
def list_alerts(
    resolved: Optional[bool] = Query(default=None),
    limit: int = Query(default=25, ge=1, le=200),
) -> dict[str, Any]:
    """Lista las alertas ambientales generadas por el sistema."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            if resolved is None:
                cur.execute(
                    """
                    SELECT id, reading_id, device_id, location, alert_type, severity,
                           metric_value::float, threshold_value::float, message,
                           resolved, created_at
                    FROM alerts
                    ORDER BY created_at DESC
                    LIMIT %s;
                    """,
                    (limit,),
                )
            else:
                cur.execute(
                    """
                    SELECT id, reading_id, device_id, location, alert_type, severity,
                           metric_value::float, threshold_value::float, message,
                           resolved, created_at
                    FROM alerts
                    WHERE resolved = %s
                    ORDER BY created_at DESC
                    LIMIT %s;
                    """,
                    (resolved, limit),
                )
            rows = cur.fetchall()
    return {"instance": config.INSTANCE_NAME, "count": len(rows), "items": rows}


@app.patch("/api/alerts/{alert_id}/resolve", dependencies=[Depends(verify_api_key)])
def resolve_alert(alert_id: int) -> dict[str, Any]:
    """Marca una alerta como resuelta desde el panel de administracion."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE alerts SET resolved = TRUE WHERE id = %s RETURNING id, resolved;",
                (alert_id,),
            )
            row = cur.fetchone()
        conn.commit()
    if not row:
        raise HTTPException(status_code=404, detail="Alerta no encontrada")
    return row


@app.get("/api/stats")
def environment_stats() -> dict[str, Any]:
    """Devuelve resumen estadistico por ubicacion y conteo general."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*)::int AS total_readings,
                       COUNT(*) FILTER (WHERE is_anomaly)::int AS anomaly_readings,
                       ROUND(AVG(temperature_c), 2)::float AS avg_temp_c,
                       ROUND(AVG(humidity_pct), 2)::float AS avg_humidity_pct,
                       ROUND(AVG(co2_ppm), 2)::float AS avg_co2_ppm
                FROM sensor_readings;
                """
            )
            summary = cur.fetchone()

            cur.execute(
                """
                SELECT COUNT(*)::int AS active_alerts
                FROM alerts
                WHERE resolved = FALSE;
                """
            )
            active_alerts = cur.fetchone()["active_alerts"]

            cur.execute(
                """
                SELECT DISTINCT ON (location)
                       location, device_id, temperature_c::float,
                       humidity_pct::float, co2_ppm::float, is_anomaly, recorded_at
                FROM sensor_readings
                ORDER BY location, recorded_at DESC;
                """
            )
            latest_by_location = cur.fetchall()

    return {
        "instance": config.INSTANCE_NAME,
        "summary": summary,
        "active_alerts": active_alerts,
        "latest_by_location": latest_by_location,
        "thresholds": {
            "temperature_c": config.TEMP_ALERT_THRESHOLD,
            "humidity_pct": config.HUMIDITY_HIGH_THRESHOLD,
            "co2_ppm": config.CO2_ALERT_THRESHOLD,
        },
    }
