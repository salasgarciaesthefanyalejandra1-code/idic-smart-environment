# Documento de Diseño de Arquitectura — IDIC Smart Environment (Módulo 2)

## 1. Propósito del Sistema
Simular e implementar una infraestructura tecnológica distribuida híbrida para el monitoreo ambiental de un campus universitario (**Smart Campus**), midiendo **temperatura (°C)**, **humedad relativa (%)** y **calidad del aire (CO₂ en ppm)** en tiempo real mediante sensores simulados o físicos, microservicios contenerizados, almacenamiento relacional, observabilidad centralizada y sincronización hacia Cloud.

---

## 2. Arquitectura por Capas

```mermaid
flowchart TB
    subgraph Capa4["Capa 4: Dispositivos IoT"]
        SIM["Simulador Python / ESP32 (DHT22)"]
    end

    subgraph Capa1["Capa 1 y 2: Infraestructura Virtualizada + Contenedores"]
        subgraph VM1["VM1: Servidor de Aplicaciones (Ubuntu Server)"]
            MQTT["Mosquitto Broker :1883"]
            PROC["Processor Worker (Python) :8001/metrics"]
            API["API REST FastAPI x1..x3 :8000"]
            NGINX["Nginx Reverse Proxy & LB :80/:8080"]
            WEB["Web Admin UI (HTML/JS)"]
        end

        subgraph VM2["VM2: Servidor de Datos (Ubuntu Server)"]
            PG[("PostgreSQL 16 :5432")]
        end

        subgraph VM3["VM3: Servidor de Monitoreo (Ubuntu Server)"]
            PROM["Prometheus :9090"]
            GRAF["Grafana :3000"]
        end
    end

    subgraph Capa3["Capa 3: Computación en la Nube (AWS / GCP)"]
        C_NGINX["Cloud Nginx + API REST :80"]
        C_PG[("Cloud PostgreSQL")]
        S3[("AWS S3 / Object Storage")]
    end

    SIM -- "MQTT QoS 1 (campus/environment/#)" --> MQTT
    MQTT --> PROC
    PROC -- "SQL Insert + Alertas" --> PG
    PROC -. "HTTP POST (X-API-Key)" .-> C_NGINX
    NGINX --> WEB
    NGINX -- "Round-Robin" --> API
    API -- "SQL Select/Insert" --> PG
    PROM -- "Scrape /metrics" --> API
    PROM -- "Scrape /metrics" --> PROC
    GRAF --> PROM
    GRAF --> PG
    C_NGINX --> C_PG
    API -. "backup_to_s3.py" .-> S3
```

---

## 3. Componentes Mínimos (Capa 2)
Cada servicio corre en su propio contenedor conectado mediante una red virtual definida (`idic_smart_env_net`):

| Servicio | Imagen / Tecnología | Puerto | Responsabilidad |
|---|---|---|---|
| **Web UI** | Nginx + HTML5/JS | `8080` | Panel administrativo en tiempo real, filtros por aula y disparo/resolución de alertas |
| **Proxy / Balanceador** | `nginx:1.27-alpine` | `8080` | Enrutamiento `/` -> Web UI y `/api/` -> instancias de API REST (`--scale api=3`) |
| **API REST** | Python + FastAPI + Uvicorn | `8000` (interno) | Endpoints `/health`, `/api/readings`, `/api/alerts`, `/api/stats`, `/metrics` |
| **Base de Datos** | `postgres:16-alpine` | `5432` | Persistencia de `sensor_readings` y `alerts` con índices temporales |
| **Broker MQTT** | `eclipse-mosquitto:2.0` | `1883`, `9001` | Mensajería IoT pub/sub con autenticación configurable por variables |
| **Procesador** | Python (`paho-mqtt` + `psycopg`) | `8001` | Consumo de eventos, validación, detección de anomalías y métricas Prometheus |
| **Monitoreo** | Prometheus + Grafana | `9090`, `3000` | Recolección de métricas y visualización histórica en tiempo real |

---

## 4. Justificación de Decisiones de Arquitectura
1. **Docker Compose sobre Kubernetes en la fase base:** Permite dominar el aislamiento de red, volúmenes y escalado horizontal (`--scale api=3`) con menor sobrecarga de RAM en equipos académicos de 8–16 GB.
2. **Separación de ingesta MQTT (`processor`) y consultas HTTP (`api`):** Desacopla el tráfico en tiempo real de los sensores de las consultas del panel web, permitiendo escalar la API independientemente sin duplicar suscripciones MQTT.
3. **Buffer local en simulador + `restart: unless-stopped`:** Garantiza continuidad operativa ante reinicios del broker o caídas transitorias de red (Experimento 4).
4. **Autenticación por capas (Experimento 5):** Escrituras HTTP protegidas con `X-API-Key` y soporte de credenciales MQTT en Mosquitto mediante `mosquitto_passwd`.
