"""Gestion de conexiones a PostgreSQL para la API REST."""

from contextlib import contextmanager
import psycopg
from psycopg.rows import dict_row

from . import config


def build_dsn() -> str:
    """Construye la cadena de conexion PostgreSQL (soporta DATABASE_URL para Cloud)."""
    if config.DATABASE_URL:
        return config.DATABASE_URL
    return (
        f"host={config.DB_HOST} "
        f"port={config.DB_PORT} "
        f"dbname={config.DB_NAME} "
        f"user={config.DB_USER} "
        f"password={config.DB_PASSWORD}"
    )


@contextmanager
def get_connection():
    """Context manager para abrir y cerrar una conexion a PostgreSQL."""
    conn = psycopg.connect(build_dsn(), row_factory=dict_row, connect_timeout=5)
    try:
        yield conn
    finally:
        conn.close()
