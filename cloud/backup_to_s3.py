"""Respaldo de lecturas ambientales hacia almacenamiento remoto AWS S3 (Capa 3)."""

import argparse
from datetime import datetime, timezone
import json
import os
import sys

import requests


def export_readings_and_upload(api_url: str, bucket: str, prefix: str = "backups/smart-env/") -> str:
    """Descarga lecturas desde la API local y las sube a S3 (o guarda copia local si dry-run)."""
    resp = requests.get(f"{api_url.rstrip('/')}/api/readings?limit=500", timeout=10)
    resp.raise_for_status()
    payload = resp.json()

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    filename = f"smart_env_backup_{timestamp}.json"
    body = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")

    try:
        import boto3
    except ImportError:
        print("Instala boto3 para subir a AWS S3: pip install boto3", file=sys.stderr)
        with open(filename, "wb") as f:
            f.write(body)
        return filename

    s3_key = f"{prefix.rstrip('/')}/{filename}"
    s3 = boto3.client("s3")
    s3.put_object(
        Bucket=bucket,
        Key=s3_key,
        Body=body,
        ContentType="application/json",
    )
    print(f"Respaldo subido correctamente a s3://{bucket}/{s3_key} ({len(payload.get('items', []))} lecturas)")
    return s3_key


def main() -> None:
    parser = argparse.ArgumentParser(description="Respaldo de datos ambientales a AWS S3")
    parser.add_argument("--api", default=os.getenv("LOCAL_API_URL", "http://localhost:8080"))
    parser.add_argument("--bucket", required=True, help="Nombre del bucket S3")
    parser.add_argument("--prefix", default="backups/smart-env/")
    args = parser.parse_args()
    export_readings_and_upload(args.api, args.bucket, args.prefix)


if __name__ == "__main__":
    main()
