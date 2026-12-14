# Guía Paso a Paso — Capa 3: Despliegue en la Nube (AWS Free Tier)

Esta guía te permite cumplir con **Capa 3 (Computación en la nube)** sin costos utilizando **AWS Free Tier** (alternativamente funciona igual en **Google Cloud Compute Engine `e2-micro`** u **Oracle Cloud Always Free**).

---

## 1. Crear Instancia Virtual en Cloud (EC2)
1. En AWS Console ve a **EC2 → Launch Instance**.
2. Selecciona:
   - **OS:** Ubuntu Server 24.04 LTS
   - **Instance type:** `t2.micro` o `t3.micro` (elegible Free Tier)
   - **Key pair:** Crea y descarga `idic-cloud.pem`
3. Configura el **Security Group (Reglas de acceso y seguridad)**:
   - `SSH (22)`: Solo **My IP** (buena práctica de seguridad).
   - `HTTP (80)`: `0.0.0.0/0` (para acceder al Dashboard y API Cloud remotamente).
   - **No abras** el puerto `5432` (PostgreSQL queda aislado en la red interna de Docker en EC2).

---

## 2. Instalar Docker y Desplegar el Servicio en EC2
Conéctate por SSH a tu instancia:
```bash
ssh -i idic-cloud.pem ubuntu@TU_IP_PUBLICA_EC2
```

Instala Docker y levanta `cloud/docker-compose.cloud.yml`:
```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
newgrp docker

git clone <URL_DE_TU_REPO> idic-smart-environment
cd idic-smart-environment
cp .env.example .env
docker compose -f cloud/docker-compose.cloud.yml up -d --build
```

Verifica desde tu navegador local:
`http://TU_IP_PUBLICA_EC2` y `http://TU_IP_PUBLICA_EC2/health`.

---

## 3. Conectar Infraestructura Local con Cloud (Sincronización en Vivo)
En tu `.env` local (o en VM1), agrega la URL pública de tu instancia Cloud:
```env
CLOUD_SYNC_URL=http://TU_IP_PUBLICA_EC2
API_KEY=idic-campus-2026
```
Reinicia el procesador local:
```bash
docker compose up -d processor
```
A partir de ese momento, cada lectura MQTT capturada localmente se almacena en tu PostgreSQL local y se replica en tiempo real hacia tu servidor Cloud.

---

## 4. Almacenamiento Remoto en AWS S3
1. Crea un bucket privado en **AWS S3** (ej. `idic-smart-env-backups-tu-equipo`).
2. Configura tus credenciales AWS (`aws configure`) o variables `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`.
3. Ejecuta el respaldo remoto:
   ```bash
   pip install boto3 requests
   python3 cloud/backup_to_s3.py --api http://localhost:8080 --bucket idic-smart-env-backups-tu-equipo
   ```
