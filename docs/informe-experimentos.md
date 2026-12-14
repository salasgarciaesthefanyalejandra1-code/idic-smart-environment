# Informe Técnico de Pruebas Experimentales — Módulo 2 (Smart Environment)

Resultados reales medidos sobre el entorno local Docker Desktop (`idic_smart_env_net`) y sobre las 3 máquinas virtuales nuevas en VirtualBox (`idic-vm1-apps`, `idic-vm2-db`, `idic-vm3-monitor`) el **13/12/2026**, junto con la sección pendiente para tu instancia Cloud.

---

## Experimento 1: Máquina Virtual frente a Contenedor
Comando ejecutado: `.\.venv\Scripts\python.exe experiments\exp1_vm_vs_container.py --image postgres:16-alpine` y mediciones reales por SSH/VirtualBox sobre `idic-vm1-apps` (`192.168.56.11`), `idic-vm2-db` (`192.168.56.12`) e `idic-vm3-monitor` (`192.168.56.13`).

| Métrica | Máquina Virtual (Ubuntu 24.04 en VirtualBox) | Contenedor Docker (medido en este equipo) | Observación |
|---|---|---|---|
| Tiempo de inicio | **`83.34 s – 85.21 s`** hasta SSH (`graphical.target` `35.07 s – 50.48 s`, kernel `11.01 s – 14.09 s`) | **`0.804 s`** (`postgres:16-alpine`) | Un contenedor arranca ~100x más rápido que una VM completa |
| Consumo de RAM (por servicio / VM) | **`406 MB – 571 MB`** usados por VM (**`1,453 MB` usados / `4,608 MB` asignados** en las 3 VMs) | **`6.90 MiB – 52.14 MiB`** por contenedor (**`~240.1 MiB`** total los 8 servicios) | VM1 `571 MB` (`2048 MB`), VM2 `406 MB` (`1024 MB`), VM3 `476 MB` (`1536 MB`) |
| Consumo de CPU / vCPU | `4` vCPUs asignadas (`2` en VM1, `1` en VM2, `1` en VM3) | **`0.00% – 3.49%`** por contenedor | Carga ligera en operación normal |
| Espacio en disco | **`2.8 GB – 3.3 GB`** usados en `/`; archivos `.vdi`: **`10.23 GB`** total (`3.24 + 3.24 + 3.75 GB`) | **`1.922 GB`** (8 imágenes) / **`2.22 MB`** (capa de contenedores) | `5` volúmenes locales = `63.62 MB` |
| Instancias simultáneas posibles (15.67 GB RAM host) | **3–6 VMs** simultáneas (con `1–2 GB` RAM c/u) | Decenas de réplicas ligeras | En Experimento 3 se escaló la API a 3 réplicas sin saturar RAM |

---

## Experimento 2: Infraestructura Local frente a Cloud
*(Pendiente de desplegar tu instancia gratuita en AWS/GCP/Oracle siguiendo [guia-cloud-aws.md](guia-cloud-aws.md))*

Comando a ejecutar tras desplegar en Cloud:
```powershell
.\.venv\Scripts\python.exe experiments\exp2_local_vs_cloud.py --local http://localhost:8080/health --cloud http://TU_IP_PUBLICA_CLOUD/health --samples 30
```

| Métrica | Infraestructura Local (Docker) | Cloud (AWS EC2 / GCP) |
|---|---|---|
| Latencia promedio (ms) | *(medir al correr exp2)* | *(medir al correr exp2)* |
| Latencia p95 (ms) | *(medir al correr exp2)* | *(medir al correr exp2)* |
| Disponibilidad (%) | *(medir al correr exp2)* | *(medir al correr exp2)* |
| Tiempo de respuesta max (ms) | *(medir al correr exp2)* | *(medir al correr exp2)* |
| Costo estimado mensual | Hardware propio | Free Tier (\$0 USD dentro de cuota gratuita) |

---

## Experimento 3: Escalabilidad (1 instancia vs 3 instancias)
Comando ejecutado (`200` peticiones, concurrencia `20` contra `http://localhost:8080/api/stats`):
`.\.venv\Scripts\python.exe experiments\exp3_scalability.py --requests 200 --concurrency 20`

| Configuración | Tiempo Total (s) | Throughput (req/s) | Latencia Promedio (ms) | Latencia p95 (ms) | Latencia Max (ms) | Errores | Instancias (`X-Handled-By`) |
|---|---|---|---|---|---|---|---|
| **1 instancia `api`** | `1.54 s` | `130.07 req/s` | `142.74 ms` | `202.01 ms` | `343.38 ms` | `0 / 200` | `bff81ac1931b` (200 reqs) |
| **3 instancias `api`** (`--scale api=3`) | `1.34 s` | `148.98 req/s` | `123.75 ms` | `212.76 ms` | `317.70 ms` | `0 / 200` | `bff81ac1931b` (68), `196ecd712a29` (77), `ff05d2ae9b96` (55) |

**Conclusión:** Nginx balanceó las peticiones en Round-Robin entre los 3 contenedores `api`, incrementando el throughput de `130.07 req/s` a `148.98 req/s` y reduciendo la latencia promedio en ~13.3%.

---

## Experimento 4: Tolerancia a Fallos
Comando ejecutado: `.\.venv\Scripts\python.exe experiments\exp4_fault_tolerance.py --container idic-mosquitto --downtime 10`

- **Lecturas iniciales registradas:** `448`
- **Falla simulada:** Detención de `idic-mosquitto` durante `10 s` y posterior reinicio.
- **Tiempo total de recuperación medido:** **`19.06 s`** (verificado en intento 4 de sondeo cada 2 s tras el reinicio).
- **Lecturas registradas tras recuperación:** `464` (el simulador encoló en buffer local durante la caída y el procesador se reconectó automáticamente sin intervención manual).

---

## Experimento 5: Seguridad
Comando ejecutado: `.\.venv\Scripts\python.exe experiments\exp5_security.py --host 127.0.0.1 --api http://localhost:8080`

1. **Escaneo de puertos en `127.0.0.1`:**
   - **Cerrados:** `22` (SSH), `80`, **`8000` (API directa aislada detrás de Nginx)**.
   - **Abiertos (servicios mapeados en Compose):** `1883` (MQTT), `3000` (Grafana), `5432` (PostgreSQL), `8001` (Métricas Processor), `8080` (Nginx), `9001` (MQTT WebSockets), `9090` (Prometheus).
2. **Autenticación API (`X-API-Key`):**
   - `POST http://localhost:8080/api/readings` sin cabecera `X-API-Key` fue rechazado con **`HTTP 401 Unauthorized`**.
3. **Vulnerabilidades de imágenes (`Trivy` / `Docker Scout`):**
   - Configurado en pipeline CI/CD ([.github/workflows/ci.yml](../.github/workflows/ci.yml)) con `aquasecurity/trivy-action`.

---

## Guion Rápido para la Defensa Técnica / Video Demo (3 minutos)
1. Mostrar `docker compose ps` con los servicios corriendo (incluyendo las 3 réplicas de `api`).
2. Abrir la Web UI (`http://localhost:8080`) y Grafana (`http://localhost:3000`) mostrando datos en vivo del simulador IoT.
3. Presionar **"Simular Alerta Térmica"** → enseñar la alerta en la Web UI y en Grafana.
4. Ejecutar `exp4_fault_tolerance.py` para provocar la caída de `idic-mosquitto` y demostrar la recuperación automática.
5. Mostrar la tabla del Experimento 3 demostrando el balanceo de carga de Nginx entre las 3 réplicas.
