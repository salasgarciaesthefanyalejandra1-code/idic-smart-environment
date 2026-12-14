"""Experimento 1: Comparacion Maquina Virtual frente a Contenedor Docker."""

import argparse
import shutil
import subprocess
import time


def run_cmd(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return proc.returncode, (proc.stdout or proc.stderr).strip()


def measure_container_startup(image: str = "postgres:16-alpine") -> float | None:
    if not shutil.which("docker"):
        return None
    start = time.perf_counter()
    code, cid = run_cmd(["docker", "run", "-d", "--rm", image, "sleep", "5"])
    elapsed = time.perf_counter() - start
    if code == 0 and cid:
        run_cmd(["docker", "stop", cid[:12]])
        return round(elapsed, 3)
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Experimento 1: VM vs Contenedor")
    parser.add_argument("--image", default="alpine:latest", help="Imagen ligera para medir arranque")
    args = parser.parse_args()

    print("=== EXPERIMENTO 1: MAQUINA VIRTUAL VS CONTENEDOR ===\n")
    if not shutil.which("docker"):
        print("[!] Docker no esta instalado en esta maquina. Ejecuta este script dentro de VM1 o donde corra Docker.")
        return

    startup = measure_container_startup(args.image)
    print(f"Tiempo de arranque contenedor ({args.image}): {startup} s" if startup else "No se pudo medir arranque.")

    print("\n--- Consumo actual de RAM y CPU por contenedor (docker stats) ---")
    _, stats_out = run_cmd(
        ["docker", "stats", "--no-stream", "--format", "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}"]
    )
    print(stats_out)

    print("\n--- Espacio en disco de imagenes (docker system df) ---")
    _, df_out = run_cmd(["docker", "system", "df"])
    print(df_out)


if __name__ == "__main__":
    main()
