"""Experimento 3: Escalabilidad (1 instancia vs 3 instancias de API tras Nginx)."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import statistics
import time
import urllib.error
import urllib.request


def single_request(url: str, timeout: float = 5.0) -> tuple[bool, float, str]:
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            resp.read()
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            handled_by = resp.headers.get("X-Handled-By", "desconocido")
            return (200 <= resp.status < 400), elapsed_ms, handled_by
    except (urllib.error.URLError, TimeoutError):
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return False, elapsed_ms, "error"


def main() -> None:
    parser = argparse.ArgumentParser(description="Experimento 3: Prueba de escalabilidad concurrente")
    parser.add_argument("--url", default="http://localhost:8080/api/stats")
    parser.add_argument("--requests", type=int, default=200, help="Total de peticiones concurrentes")
    parser.add_argument("--concurrency", type=int, default=20, help="Hilos simultaneos")
    args = parser.parse_args()

    print(f"=== EXPERIMENTO 3: ESCALABILIDAD ({args.requests} reqs, concurrencia={args.concurrency}) ===")
    t0 = time.perf_counter()
    latencies: list[float] = []
    instances: Counter[str] = Counter()
    ok_count = 0
    err_count = 0

    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futures = [pool.submit(single_request, args.url) for _ in range(args.requests)]
        for fut in as_completed(futures):
            ok, ms, instance = fut.result()
            latencies.append(ms)
            if ok:
                ok_count += 1
                instances[instance] += 1
            else:
                err_count += 1

    total_sec = time.perf_counter() - t0
    sorted_lat = sorted(latencies)
    p95 = sorted_lat[max(0, int(len(sorted_lat) * 0.95) - 1)]

    print(f"Tiempo total: {total_sec:.2f} s | Throughput: {args.requests / total_sec:.2f} req/s")
    print(f"Exitosas: {ok_count} | Errores: {err_count}")
    print(f"Latencia avg: {statistics.mean(latencies):.2f} ms | p95: {p95:.2f} ms | max: {max(latencies):.2f} ms")
    print("Distribucion por instancia API (X-Handled-By):")
    for inst, count in instances.items():
        print(f"  - {inst}: {count} peticiones")


if __name__ == "__main__":
    main()
