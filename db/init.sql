-- ============================================================
-- IDIC - Smart Environment: Esquema de Base de Datos PostgreSQL
-- ============================================================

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

CREATE INDEX IF NOT EXISTS idx_readings_location_time
    ON sensor_readings (location, recorded_at DESC);

CREATE INDEX IF NOT EXISTS idx_readings_recorded_at
    ON sensor_readings (recorded_at DESC);

CREATE INDEX IF NOT EXISTS idx_alerts_created_at
    ON alerts (created_at DESC);
