# Local Development Guide (Windows & Hybrid Workstations)

**Document ID:** `ENG-DEV-001`  
**Classification:** Developer Environment Standard  
**Primary Scripts:** `local_setup.ps1`, `local_stop.ps1`, `local_status.ps1`, `local_logs.ps1`  

---

## 1. Prerequisites Checklist

Ensure your development machine has the following tools installed and available in `PATH`:

- **Python & uv:** Python 3.12+ (or [uv package manager](https://github.com/astral-sh/uv) recommended).
- **Node.js & pnpm:** Node.js v22+ and pnpm v11+ (`npm install -g pnpm@11.25.0`).
- **Git:** Git for Windows (v2.40+).
- **Docker Desktop:** Optional for native dev, required if using Docker-assisted PostgreSQL/Redis (`docker compose up -d db redis minio`).

---

## 2. Quickstart: 1-Command Startup

To initialize and start the entire local development environment in PowerShell:

```powershell
.\local_setup.ps1
```

### What `local_setup.ps1` does automatically:
1. **Checks Prerequisites:** Verifies Python/uv, Node.js, pnpm, and Git.
2. **Scans Ports:** Checks ports 8000 (FastAPI), 3000 (Admin Portal), 3001 (Customer Portal), 5432 (Postgres), 6379 (Redis). Detects conflicts without killing unrelated processes.
3. **Prepares Environment:** Automatically copies `.env.example` to `.env` if `.env` does not exist (never overwrites existing configurations).
4. **Starts Backing Infrastructure:** Checks if PostgreSQL and Redis are running locally. If not, starts them automatically via Docker Compose.
5. **Configures Python:** Creates `.venv` using `uv venv` and installs backend dependencies.
6. **Configures Frontend:** Synchronizes workspace dependencies with `pnpm install`.
7. **Runs Migrations:** Safely executes `alembic upgrade head`.
8. **Launches Applications:** Starts FastAPI on port 8000 and frontends on ports 3000/3001, saving PIDs in `.local/run/`.
9. **Displays Status Dashboard:** Prints all service URLs and management commands.

---

## 3. Daily Developer Commands

### Check Running Service Status
```powershell
.\local_status.ps1
```
Displays listening ports, process names, PIDs, and live HTTP health check statuses.

### View Service Logs
```powershell
# Tail backend logs
.\local_logs.ps1 -Service backend -Tail

# View all recent logs
.\local_logs.ps1 -Service all
```

### Stop Development Services
```powershell
# Stop all spawned background processes cleanly
.\local_stop.ps1

# Stop processes AND stop Docker containers
.\local_stop.ps1 -StopDocker
```

### Restart Environment
```powershell
.\local_setup.ps1 -Action Restart
```

### Infrastructure Only (DB, Redis, MinIO)
```powershell
.\local_setup.ps1 -Action InfraOnly
```

---

## 4. Default Local Service Endpoints

| Service | Port | Endpoint URL | Default Credentials |
| :--- | :---: | :--- | :--- |
| **FastAPI Backend** | `8000` | `http://localhost:8000` | N/A |
| **Swagger OpenAPI Docs** | `8000` | `http://localhost:8000/docs` | N/A |
| **Platform Admin Portal** | `3000` | `http://localhost:3000` | `admin@enterprise.com` / `Admin@1234!` |
| **Customer & Agency Portal**| `3001` | `http://localhost:3001` | `partner@demo.com` / `Partner@1234!` |
| **PostgreSQL 16** | `5432` | `localhost:5432` | `postgres` / `dev_postgres_secret` |
| **Redis 7.2** | `6379` | `localhost:6379` | `:dev_redis_secret` |
| **MinIO Media Store** | `9000` | `http://localhost:9000` | `minioadmin` / `minioadmin` |
| **MinIO Web Console** | `9001` | `http://localhost:9001` | `minioadmin` / `minioadmin` |

---

## 5. Troubleshooting Common Issues

### Port Conflict Warning
If port 8000 or 3000 is occupied by a previous orphaned process, run:
```powershell
.\local_stop.ps1
```
If an unrelated Windows application is holding the port, inspect the PID reported by `.\local_status.ps1` and close it in Windows Task Manager.

### Docker Daemon Not Running
If you do not have Docker running, you can run PostgreSQL and Redis directly as native Windows services. As long as ports 5432 and 6379 are listening, `local_setup.ps1` automatically detects them and bypasses Docker.
