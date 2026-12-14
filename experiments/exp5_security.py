"""Experimento 5: Auditoria basica de seguridad (puertos, auth API y checklist Trivy)."""

import argparse
import json
import socket
import urllib.error
import urllib.request


COMMON_PORTS = {
    22: "SSH",
    80: "HTTP/Nginx",
    1883: "MQTT",
    3000: "Grafana",
    5432: "PostgreSQL",
    8000: "API directa",
    8001: "Metricas Processor",
    8080: "Nginx Local",
    9001: "MQTT WebSockets",
    9090: "Prometheus",
}


def check_ports(host: str) -> None:
    print(f"--- Escaneo de puertos en {host} ---")
    for port, label in COMMON_PORTS.items():
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.8)
            is_open = sock.connect_ex((host, port)) == 0
            state = "ABIERTO" if is_open else "cerrado"
            print(f"  Puerto {port:<5} ({label:<20}): {state}")


def check_api_auth(base_url: str) -> None:
    print(f"\n--- Prueba de autenticacion X-API-Key en {base_url}/api/readings ---")
    payload = json.dumps(
        {
            "device_id": "sec-audit",
            "location": "aula-101",
            "temperature_c": 22.0,
            "humidity_pct": 50.0,
            "co2_ppm": 450.0,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/readings",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=4.0) as resp:
            print(f"  [ALERTA] POST sin API key aceptado (HTTP {resp.status}). Configura API_KEY en .env!")
    except urllib.error.HTTPError as err:
        if err.code == 401:
            print("  [OK] POST sin API key bloqueado correctamente con HTTP 401 Unauthorized.")
        else:
            print(f"  [INFO] Respuesta inesperada HTTP {err.code}")
    except urllib.error.URLError as exc:
        print(f"  [!] No se pudo conectar a {base_url}: {exc}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Experimento 5: Seguridad")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--api", default="http://localhost:8080")
    args = parser.parse_args()

    print("=== EXPERIMENTO 5: SEGURIDAD DE INFRAESTRUCTURA ===\n")
    check_ports(args.host)
    check_api_auth(args.api)
    print("\n--- Comandos recomendados para escaneo de vulnerabilidades de imagenes ---")
    print("  trivy image --severity HIGH,CRITICAL idic-smart-environment-api")
    print("  trivy image --severity HIGH,CRITICAL idic-smart-environment-processor")
    print("  docker scout cves idic-smart-environment-api")


if __name__ == "__main__":
    main()
