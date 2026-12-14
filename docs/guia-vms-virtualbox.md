# Guía Paso a Paso — Capa 1: 3 Máquinas Virtuales en VirtualBox

Esta guía describe cómo desplegar el módulo **Smart Environment** distribuido en **3 máquinas virtuales Ubuntu Server 24.04 LTS** como exige la Capa 1 del proyecto.

---

## 1. Asignación de Recursos e IPs

| Máquina Virtual | Rol | vCPU | RAM | Disco | IP Estática (Red Solo-Anfitrión / Puente) |
|---|---|---|---|---|---|
| **VM1 (`idic-vm1-apps`)** | Servidor de Aplicaciones (Docker, Mosquitto, API, Processor, Nginx, Simulador) | 2 | 2.5–3 GB | 20 GB | `192.168.56.11` |
| **VM2 (`idic-vm2-db`)** | Servidor de Base de Datos (PostgreSQL) | 1 | 1.5 GB | 15 GB | `192.168.56.12` |
| **VM3 (`idic-vm3-monitor`)** | Servidor de Monitoreo (Prometheus + Grafana) | 1 | 1.5 GB | 15 GB | `192.168.56.13` |

> **Nota para PCs con 8 GB de RAM:** Puedes bajar VM2 a 1 GB y VM3 a 1 GB. Si usas adaptador **NAT + Red Solo-Anfitrión (Host-Only)** en cada VM, todas tendrán acceso a Internet (NAT) y comunicación privada estable entre sí (Host-Only `192.168.56.0/24`).

---

## 2. Preparación común en las 3 VMs (Ubuntu Server)
En cada VM instala Docker y Docker Compose:

```bash
sudo apt update && sudo apt install -y git curl ca-certificates
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
newgrp docker
```

Clona tu repositorio en cada VM:
```bash
git clone <URL_DE_TU_REPO> idic-smart-environment
cd idic-smart-environment
cp .env.example .env
```

Verifica conectividad entre máquinas (`ping`):
```bash
ping -c 3 192.168.56.11
ping -c 3 192.168.56.12
ping -c 3 192.168.56.13
```

---

## 3. Despliegue por Máquina Virtual

### Paso A — VM2 (Base de Datos: `192.168.56.12`)
```bash
docker compose -f docker-compose.vm2-db.yml up -d
docker compose -f docker-compose.vm2-db.yml ps
```

### Paso B — VM1 (Aplicaciones + IoT: `192.168.56.11`)
1. Edita `.env` en VM1 para apuntar la base de datos a VM2:
   ```env
   DB_HOST=192.168.56.12
   ```
2. Levanta los contenedores de aplicaciones:
   ```bash
   docker compose -f docker-compose.vm1-apps.yml up -d --build
   ```
3. Verifica en VM1:
   ```bash
   curl http://localhost/health
   ```

### Paso C — VM3 (Monitoreo: `192.168.56.13`)
1. Actualiza los targets en `monitoring/prometheus/prometheus.yml` con la IP de VM1:
   ```yaml
   - job_name: "smart-environment-api"
     static_configs:
       - targets: ["192.168.56.11:8000"]
   - job_name: "smart-environment-processor"
     static_configs:
       - targets: ["192.168.56.11:8001"]
   ```
2. Actualiza la URL de PostgreSQL en `monitoring/grafana/provisioning/datasources/datasource.yml` a `192.168.56.12:5432`.
3. Levanta Prometheus y Grafana:
   ```bash
   docker compose -f docker-compose.vm3-monitor.yml up -d
   ```
4. Abre desde tu navegador anfitrión:
   - Web App: `http://192.168.56.11`
   - Grafana: `http://192.168.56.13:3000`
   - Prometheus: `http://192.168.56.13:9090`
