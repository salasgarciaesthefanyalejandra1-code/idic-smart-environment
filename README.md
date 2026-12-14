# IDIC — Smart Campus: Módulo 2 (Smart Environment)

Proyecto integrador de infraestructura distribuida híbrida mediante virtualización, contenedores Docker, microservicios, Cloud Computing e IoT (MQTT), enfocado en el **monitoreo ambiental inteligente de un campus universitario** (temperatura, humedad y calidad del aire CO₂).

---

## Estructura del Proyecto

```text
idic-smart-environment/
├── docker-compose.yml              # Stack completo en contenedores (red virtual idic_smart_env_net)
├── docker-compose.vm1-apps.yml     # Despliegue distribuido VM1 (Apps, MQTT, Nginx, Simulador)
├── docker-compose.vm2-db.yml       # Despliegue distribuido VM2 (PostgreSQL)
├── docker-compose.vm3-monitor.yml  # Despliegue distribuido VM3 (Prometheus + Grafana)
├── db/init.sql                     # Esquema relacional PostgreSQL (sensor_readings, alerts)
├── mosquitto/                      # Broker MQTT Eclipse Mosquitto + auth dinamica
├── nginx/                          # Proxy inverso y balanceador de carga para la API
├── web/index.html                  # Interfaz web de administracion en tiempo real
├── services/
│   ├── api/                        # Microservicio API REST (FastAPI + /metrics Prometheus)
│   └── processor/                  # Worker MQTT -> validacion, alertas, PostgreSQL y Cloud Sync
├── iot-simulator/                  # Simulador IoT Python (+ codigo opcional ESP32)
├── monitoring/                     # Configuracion Prometheus y Dashboard auto-cargado Grafana
├── cloud/                          # Compose Cloud (EC2/GCP) y script de respaldo AWS S3
├── experiments/                    # Scripts automatizados para los 5 experimentos obligatorios
├── tests/                          # Pruebas unitarias
├── .github/workflows/ci.yml        # Pipeline CI/CD con pruebas + Trivy security scan
└── docs/                           # Documentacion de arquitectura, VMs, Cloud e informe
```

---

## Inicio Rápido (Modo Local con Docker)

1. Copia el archivo de variables de entorno:
   ```bash
   cp .env.example .env
   ```
2. Levanta toda la infraestructura:
   ```bash
   docker compose up -d --build
   ```
3. Accede a los servicios:
   - **Interfaz Web (Admin Smart Environment):** http://localhost:8080
   - **API REST (Swagger):** http://localhost:8080/api/stats (o http://localhost:8080/health)
   - **Grafana Dashboard:** http://localhost:3000 (`admin` / `idic_admin`)
   - **Prometheus:** http://localhost:9090
   - **Broker MQTT:** `localhost:1883`

---

## Despliegue en 3 Máquinas Virtuales (Capa 1) y Cloud (Capa 3)

- Guía de VirtualBox + Ubuntu Server (VM1, VM2, VM3): [docs/guia-vms-virtualbox.md](docs/guia-vms-virtualbox.md)
- Guía de despliegue gratuito en AWS EC2 + S3: [docs/guia-cloud-aws.md](docs/guia-cloud-aws.md)
- Diseño de arquitectura y diagramas: [docs/arquitectura.md](docs/arquitectura.md)

---

## Ejecución de los 5 Experimentos Obligatorios

1. **Experimento 1 (VM vs Contenedor):**
   ```bash
   python3 experiments/exp1_vm_vs_container.py
   ```
2. **Experimento 2 (Local vs Cloud):**
   ```bash
   python3 experiments/exp2_local_vs_cloud.py --local http://localhost:8080/health --cloud http://IP_PUBLICA_CLOUD/health
   ```
3. **Experimento 3 (Escalabilidad: 1 vs 3 instancias API tras Nginx):**
   ```bash
   # Con 1 instancia:
   python3 experiments/exp3_scalability.py --requests 200 --concurrency 20
   # Escalar a 3 instancias y repetir:
   docker compose up -d --scale api=3
   python3 experiments/exp3_scalability.py --requests 200 --concurrency 20
   ```
4. **Experimento 4 (Tolerancia a fallos):**
   ```bash
   python3 experiments/exp4_fault_tolerance.py --container idic-mosquitto --downtime 10
   ```
5. **Experimento 5 (Seguridad):**
   ```bash
   python3 experiments/exp5_security.py --host 127.0.0.1 --api http://localhost:8080
   ```

Plantilla para documentar los resultados: [docs/informe-experimentos.md](docs/informe-experimentos.md)
