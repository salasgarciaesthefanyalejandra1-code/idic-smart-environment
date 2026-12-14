"""Experimento 2: Comparacion de Infraestructura Local vs Cloud (latencia y disponibilidad)."""

import argparse
import statistics
import time
import urllib.error
import urllib.request


def probe_endpoint(url: str, samples: int, timeout: float = 5.0) -> dict:
    latencies_ms: list[float] = []
    success = 0

    for _ in range(samples):
        start = time.perf_counter()
        try:
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                resp.read()
                if 200 <= resp.status < 400:
                    success += 1
                    latencies_ms.append((time.perf_counter() - start) * 1000.0)
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(0.1)

    availability = (success / samples) * 100.0 if samples else 0.0
    if latencies_ms:
        sorted_lat = sorted(latencies_ms)
        p95_idx = max(0, int(len(sorted_lat) * 0.95) - 1)
        return {
            "url": url,
            "samples": samples,
            "success": success,
            "availability_pct": round(availability, 2),
            "avg_ms": round(statistics.mean(latencies_ms), 2),
            "min_ms": round(min(latencies_ms), 2),
            "max_ms": round(max(latencies_ms), 2),
            "p95_ms": round(sorted_lat[p95_idx], 2),
        }
    return {
        "url": url,
        "samples": samples,
        "success": 0,
        "availability_pct": 0.0,
        "avg_ms": None,
        "min_ms": None,
        "max_ms": None,
        "p95_ms": None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Experimento 2: Local vs Cloud")
    parser.add_argument("--local", default="http://localhost:8080/health", help="URL local")
    parser.add_argument("--cloud", required=True, help="URL desplegada en Cloud (ej. http://IP_EC2/health)")
    parser.add_argument("--samples", type=int, default=30, help="Numero de muestras por entorno")
    args = parser.parse_args()

    print("=== EXPERIMENTO 2: INFRAESTRUCTURA LOCAL VS CLOUD ===\n")
    local_res = probe_endpoint(args.local, args.samples)
    cloud_res = probe_endpoint(args.cloud, args.samples)

    for label, res in [("LOCAL", local_res), ("CLOUD", cloud_res)]:
        print(f"[{label}] {res['url']}")
        print(f"  Disponibilidad: {res['availability_pct']}% ({res['success']}/{res['samples']})")
        print(f"  Latencia (ms): avg={res['avg_ms']} | min={res['min_ms']} | p95={res['p95_ms']} | max={res['max_ms']}\n")


if __name__ == "__main__":
    main()
