# Local Development Guide (Windows & Hybrid Workstations)

**Document ID:** `ENG-DEV-001`  
**Classification:** Developer Environment Standard  
**Primary Orchestrator:** [`enterprise.ps1`](file:///d:/scratch/Social_Media_Tool/enterprise.ps1)

---

## 1. Prerequisites Checklist

Ensure your development machine has the following tools installed and available in `PATH`:

- **Python & uv:** Python 3.12+ and [uv package manager](https://github.com/astral-sh/uv).
- **Node.js & pnpm:** Node.js v22+ and pnpm v11+ (`npm install -g pnpm@11.25.0`).
- **Git:** Git for Windows (v2.40+).
- **Docker Desktop:** Required for containerized PostgreSQL 16, Redis 7.2, and Silo S3 (`docker compose up -d --wait db redis minio`).

---

## 2. Quickstart: 1-Command Startup

Initialize and start the entire local development environment in PowerShell:

```powershell
.\enterprise.ps1 -Action start
```

### What `.\enterprise.ps1 -Action start` does automatically:
1. **Checks Prerequisites:** Verifies Python/uv, Node.js, pnpm, and Git.
2. **Prepares Environment:** Copies `.env.example` to `.env` if `.env` does not exist (preserves existing files).
3. **Starts Backing Infrastructure:** Starts PostgreSQL 16, Redis 7.2, and Silo/MinIO S3 via `docker compose up -d --wait` if ports 5432, 6379, or 9000 are not already active.
4. **Configures Python:** Initializes root `.venv` and installs `apps/backend[dev]`.
5. **Configures Frontend:** Synchronizes pnpm workspace packages.
6. **Runs Migrations:** Executes `alembic upgrade head`.
7. **Launches Applications:** Starts FastAPI (`:8000`), Celery worker, Admin Console (`:3000`), and Customer Portal (`:3001`), saving PIDs under `.local/run/`.

---

## 3. Daily Developer Commands

```powershell
# Inspect listening ports, HTTP health probes, Celery worker & Docker containers
.\enterprise.ps1 -Action status

# Tail backend or frontend logs
.\enterprise.ps1 -Action logs -Service backend -Tail

# Stop local processes cleanly (add -StopDocker to stop Docker containers as well)
.\enterprise.ps1 -Action stop

# Restart local development stack
.\enterprise.ps1 -Action restart

# Start backing infrastructure only (DB, Redis, Silo S3)
.\enterprise.ps1 -Action infra

# Run quality gates & unit/integration suites (Ruff, Pytest, ESLint, tsc, Vitest, cSpell)
.\enterprise.ps1 -Action test

# Execute full-stack Backend + Playwright Browser E2E and build reports/e2e/e2e_report.html
.\enterprise.ps1 -Action e2e -OpenBrowser
```

---

## 4. Default Local Service Endpoints

| Service | Port | Endpoint URL | Default Dev Credentials |
| :--- | :---: | :--- | :--- |
| **FastAPI Backend** | `8000` | `http://localhost:8000` | Bearer JWT (`/api/v1/auth/login`) |
| **Swagger OpenAPI Docs** | `8000` | `http://localhost:8000/docs` | N/A |
| **Platform Admin Portal** | `3000` | `http://localhost:3000` | `admin@damco.example.com` / `AdminPass123!` |
| **Customer Portal (Owner)** | `3001` | `http://localhost:3001` | `owner@damco.example.com` / `OwnerPass123!` (plus `orgadmin`, `member`, `collaborator`, `viewer`, `agency` — see `README.md`) |
| **PostgreSQL 16 (pgvector)**| `5432` | `localhost:5432` | DB `marketing_platform` (`postgres` / `dev_postgres_secret`) |
| **Redis 7.2** | `6379` | `localhost:6379` | Auth: `dev_redis_secret` |
| **Silo / MinIO S3 API** | `9000` | `http://localhost:9000` | `minioadmin` / `minioadmin` |
| **Silo / MinIO Console** | `9001` | `http://localhost:9001` | `minioadmin` / `minioadmin` |

---

## 5. Troubleshooting

- **Port Conflicts:** Inspect active PIDs via `.\enterprise.ps1 -Action status` or stop tracked local processes via `.\enterprise.ps1 -Action stop`.
- **Docker Full Stack Mode:** Run `.\enterprise.ps1 -Action start -DockerAll` to run all 7 services inside Docker containers (`docker compose up -d --build --wait`).
- **E2E Automation Details:** See [`docs/testing/E2E_TESTING_GUIDE.md`](file:///d:/scratch/Social_Media_Tool/docs/testing/E2E_TESTING_GUIDE.md).
