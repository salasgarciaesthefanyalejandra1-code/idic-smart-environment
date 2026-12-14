"""Experimento 4: Tolerancia a fallos y recuperacion ante caida de contenedores."""

import argparse
import json
import shutil
import subprocess
import time
import urllib.error
import urllib.request


def get_json(url: str) -> dict | None:
    try:
        with urllib.request.urlopen(url, timeout=3.0) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Experimento 4: Tolerancia a fallos")
    parser.add_argument("--api", default="http://localhost:8080")
    parser.add_argument("--container", default="idic-mosquitto", help="Contenedor a detener y reiniciar")
    parser.add_argument("--downtime", type=int, default=10, help="Segundos detenido antes de reiniciar")
    args = parser.parse_args()

    print("=== EXPERIMENTO 4: TOLERANCIA A FALLOS ===")
    before = get_json(f"{args.api.rstrip('/')}/api/stats")
    if not before:
        print(f"[!] No hay respuesta inicial desde {args.api}/api/stats")
        return

    initial_count = before["summary"]["total_readings"]
    print(f"Lecturas iniciales registradas: {initial_count}")

    if not shutil.which("docker"):
        print("[!] Docker no disponible aqui. Deten manualmente el broker/contenedor y mide la recuperacion.")
        return

    print(f"Deteniendo contenedor '{args.container}' por {args.downtime}s...")
    t_down = time.perf_counter()
    subprocess.run(["docker", "stop", args.container], check=True)
    time.sleep(args.downtime)

    print(f"Iniciando nuevamente '{args.container}'...")
    subprocess.run(["docker", "start", args.container], check=True)

    recovered_at = None
    for attempt in range(1, 31):
        time.sleep(2)
        current = get_json(f"{args.api.rstrip('/')}/api/stats")
        if current and current["summary"]["total_readings"] > initial_count:
            recovered_at = time.perf_counter() - t_down
            print(
                f"[OK] Sistema recuperado en {recovered_at:.2f}s (intento {attempt}). "
                f"Lecturas actuales: {current['summary']['total_readings']}"
            )
            break
    if recovered_at is None:
        print("[!] El conteo de lecturas no aumento en 60s. Revisa 'docker logs idic-processor'.")


if __name__ == "__main__":
    main()
