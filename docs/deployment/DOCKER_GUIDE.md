# Docker & Container Architecture Guide

**Document ID:** `ENG-DOCKER-001`  
**Classification:** Container Operations & Orchestration Standard  
**Compose Files:** `docker-compose.yml`, `docker-compose.override.example.yml`  

---

## 1. Container Architecture Overview

The platform provides a production-grade Docker Compose architecture supporting both complete containerized execution and local hybrid development.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       Docker Bridge Network (marketing_network)              │
│                                                                             │
│  ┌──────────────────────┐  ┌──────────────────────┐  ┌────────────────────┐ │
│  │   web-admin (3000)   │  │  web-customer (3001) │  │   minio (9000/9001)│ │
│  │   Next.js 15 App     │  │  Next.js 15 Portal   │  │   S3 Asset Store   │ │
│  └──────────┬───────────┘  └──────────┬───────────┘  └─────────┬──────────┘ │
│             │                         │                        │            │
│             ▼                         ▼                        │            │
│  ┌────────────────────────────────────────────────────────┐    │            │
│  │             backend (FastAPI / Port 8000)              │◄───┘            │
│  └───────────┬────────────────────────────────────────────┘                 │
│              │                                                              │
│              ├─────────────────────────────────┐                            │
│              ▼                                 ▼                            │
│  ┌────────────────────────┐      ┌───────────────────────────┐              │
│  │     db (Port 5432)     │      │     redis (Port 6379)     │              │
│  │  PostgreSQL 16 pgvector│      │   Redis 7.2 Broker/Cache  │              │
│  │  [postgres_data volume]│      │    [redis_data volume]    │              │
│  └────────────────────────┘      └─────────────┬─────────────┘              │
│                                                │                            │
│                                                ▼                            │
│                                  ┌───────────────────────────┐              │
│                                  │          worker           │              │
│                                  │   Celery Task Consumer    │              │
│                                  └───────────────────────────┘              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Common Docker Compose Commands

### Start All Services (Detached Mode)
```bash
docker compose up -d
```

### Start Backing Infrastructure Only (DB, Redis, MinIO)
```bash
docker compose up -d db redis minio
```

### Inspect Container Status & Health
```bash
docker compose ps
```

### Tail Container Logs
```bash
# Tail all container logs
docker compose logs -f

# Tail backend API logs only
docker compose logs -f backend

# Tail Celery worker logs
docker compose logs -f worker
```

### Stop All Services
```bash
docker compose down
```

### Stop All Services and Erase Persistent Data (CAUTION)
```bash
docker compose down -v
```

---

## 3. Persistent Volumes

| Volume Name | Target Path inside Container | Service | Purpose |
| :--- | :--- | :--- | :--- |
| `postgres_data` | `/var/lib/postgresql/data` | `db` | PostgreSQL 16 database files and pgvector indexes. |
| `redis_data` | `/data` | `redis` | Redis append-only file (AOF) persistence. |
| `minio_data` | `/data` | `minio` | S3-compatible local media upload buckets. |

---

## 4. Local Development Live Reload (Override File)

To mount your local source code into the running containers for live hot-reloading:

1. Copy the override example:
   ```powershell
   Copy-Item docker-compose.override.example.yml docker-compose.override.yml
   ```
2. Start containers:
   ```bash
   docker compose up -d
   ```
   Docker automatically merges `docker-compose.yml` with `docker-compose.override.yml`, mounting `./apps/backend` and enabling uvicorn `--reload`.
