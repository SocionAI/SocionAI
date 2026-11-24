# Production VPS Deployment Guide

**Document ID:** `ENG-VPS-001`  
**Classification:** Production Infrastructure Specification  
**Orchestrator:** `setup_deployment.ps1` / Linux Bash counterpart  

---

## 1. VPS Host Sizing & Minimum Requirements

For single-host VPS production deployments running the backend, Celery workers, PostgreSQL 16, and Redis:

- **OS:** Ubuntu 24.04 LTS or Debian 12 (or Windows Server 2022).
- **CPU:** Minimum 4 vCPUs (Recommended 8 vCPUs).
- **RAM:** Minimum 8 GB (Recommended 16 GB).
- **Storage:** Minimum 80 GB NVMe SSD.
- **Docker:** Docker Engine 26+ and Docker Compose v2+.

---

## 2. NGINX Reverse Proxy & TLS Configuration

Deploy an NGINX reverse proxy on the VPS to terminate TLS 1.3 with Let's Encrypt certificates and proxy traffic to backend port 8000:

```nginx
# /etc/nginx/sites-available/api.yourdomain.com.conf
server {
    listen 80;
    server_name api.yourdomain.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name api.yourdomain.com;

    ssl_certificate /etc/letsencrypt/live/api.yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.yourdomain.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;

    client_max_body_size 50M;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 90;
    }

    # WebSocket proxy for live notifications
    location /ws/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
    }
}
```

---

## 3. Production Deployment Execution

1. **Clone repository on VPS:**
   ```bash
   git clone <repo_url> /opt/marketing_platform
   cd /opt/marketing_platform
   ```
2. **Configure Production Environment (`.env.production`):**
   ```bash
   cp .env.example .env.production
   nano .env.production
   # Populate real production secrets (AES_SECRET_KEY, JWT_SECRET_KEY, DB passwords)
   ```
3. **Execute Safe Deployment Orchestrator:**
   ```powershell
   # In PowerShell:
   .\setup_deployment.ps1 -Action deploy

   # Or in Linux Bash:
   docker compose --env-file .env.production up -d --build
   ```

---

## 4. Database Backup & Disaster Recovery

The deployment script executes an automated snapshot before any migration:
- Backups are stored in `backups/db_backup_YYYYMMDD_HHMMSS.sql`.
- Manual snapshot command:
  ```bash
  docker compose exec -T db pg_dump -U postgres marketing_platform > /opt/backups/backup_$(date +%Y%m%d_%H%M%S).sql
  ```
- Restoration command:
  ```bash
  docker compose exec -T db psql -U postgres marketing_platform < /opt/backups/backup_target.sql
  ```
