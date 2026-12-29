# Local Development Guide (Windows & Hybrid Workstations)

**Document ID:** `ENG-DEV-001`  
**Classification:** Developer Environment Standard  
**Primary Orchestrator:** [`enterprise.ps1`](file:///d:/GitHub/rakshakar/SocionAI/enterprise.ps1)

---

## 1. Prerequisites Checklist

Ensure your development machine has the following tools installed and available in `PATH`:

- **Python & uv:** Python **3.15.2** (`.python-version`) and **uv 0.13.10** ([uv package manager](https://github.com/astral-sh/uv), project-local under `.local/tools/uv-0.13.10/`).
- **Node.js & pnpm:** Node.js **26.13.1 LTS** (`.node-version`) and **pnpm 12.25.1** (`packageManager` pin, project-local under `.local/tools/pnpm-12.25.1/`).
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
4. **Configures Python:** Initializes `.local/venv-latest` (or `.venv`) and installs `apps/backend[dev]`.
5. **Configures Frontend:** Synchronizes pnpm workspace packages.
6. **Runs Migrations:** Executes `alembic upgrade head`.
7. **Launches Applications:** Starts FastAPI (`:8000`), Celery worker & Beat, DEV Mailpit (`:8025` / `:1025`), Admin Console (`:3000`), and Customer Portal (`:3001`), saving PIDs under `.local/run/`.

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
| **Platform Admin Portal** | `3000` | `http://localhost:3000` | `admin@socionai.example.com` / `AdminPass123!` |
| **Customer & Agency Portal** | `3001` | `http://localhost:3001` | `owner@socionai.example.com` / `OwnerPass123!` (plus `orgadmin`, `member`, `collaborator`, `viewer`, `agency` — see `README.md`) |
| **Mobile Companion App (`apps/mobile`)** | `8000` (API) | `http://localhost:8000` (`10.0.2.2:8000` emulator) | Same Customer, Agency, and Enterprise logins (`owner@`, `orgadmin@`, `member@`, `collaborator@`, `viewer@`, `agency@`, `admin@`) |
| **DEV Email Inbox (Mailpit)** | `8025` / `1025` | `http://localhost:8025` | None in DEV (captures local OTP/verification emails) |
| **PostgreSQL 16 (pgvector)**| `5432` | `localhost:5432` | DB `marketing_platform` (`postgres` / `dev_postgres_secret`, RLS role `socionai_app`) |
| **Redis 7.2** | `6379` | `localhost:6379` | Auth: `dev_redis_secret` |
| **Silo / MinIO S3 API** | `9000` | `http://localhost:9000` | `minioadmin` / `minioadmin` |
| **Silo / MinIO Console** | `9001` | `http://localhost:9001` | `minioadmin` / `minioadmin` |

---

## 5. Troubleshooting

- **Port Conflicts:** Inspect active PIDs via `.\enterprise.ps1 -Action status` or stop tracked local processes via `.\enterprise.ps1 -Action stop`.
- **Docker Full Stack Mode:** Run `.\enterprise.ps1 -Action start -DockerAll` to run all 9 runtime services inside Docker containers (`docker compose up -d --build --wait`), then `.\enterprise.ps1 -Action seed` if accounts are not yet seeded.
- **E2E Automation Details:** See [`docs/testing/E2E_TESTING_GUIDE.md`](file:///d:/GitHub/rakshakar/SocionAI/docs/testing/E2E_TESTING_GUIDE.md).
