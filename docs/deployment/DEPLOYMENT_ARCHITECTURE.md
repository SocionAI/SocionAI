# Production Deployment Architecture

**Document ID:** `ENG-DEP-001`  
**Classification:** Cloud Infrastructure & Deployment Specification  
**Target Environments:** AWS (ECS/EKS) / GCP (Cloud Run/GKE) / Kubernetes  

---

## 1. Production Topology Overview

```mermaid
flowchart TD
    subgraph Edge["Global Edge Ingress"]
        CF["Cloudflare / Cloud Ingress<br/>TLS 1.3 | WAF | CDN Caching"]
    end

    subgraph Compute["Compute Cluster (Container Orchestration)"]
        ALB["Application Load Balancer"]
        API_NODES["FastAPI API Pods<br/>(Horizontal Autoscaling: 3 - 20 pods)"]
        WORKER_PUB["Publishing Worker Pods<br/>(Autoscaling on Queue Depth)"]
        WORKER_AI["AI / Media Worker Pods"]
        WORKER_SYNC["Channel Sync Worker Pods"]
        BEAT_NODE["Celery Beat Scheduler (Active/Standby)"]
    end

    subgraph DataTier["Managed Cloud Data Tier"]
        RDS_PRIMARY[("PostgreSQL 16 Primary<br/>Multi-AZ Failover")]
        RDS_REPLICA[("PostgreSQL 16 Read Replica")]
        REDIS_CLUSTER[("Redis 7 High-Availability Cluster")]
        S3_STORAGE[("Cloud Object Storage (S3 / GCS)<br/>Static Media Assets")]
    end

    CF --> ALB --> API_NODES
    API_NODES --> RDS_PRIMARY
    API_NODES --> RDS_REPLICA
    API_NODES --> REDIS_CLUSTER
    BEAT_NODE --> REDIS_CLUSTER
    REDIS_CLUSTER --> WORKER_PUB & WORKER_AI & WORKER_SYNC
    WORKER_PUB & WORKER_AI & WORKER_SYNC --> RDS_PRIMARY
    WORKER_PUB & WORKER_AI & WORKER_SYNC --> S3_STORAGE
```

---

## 2. Multi-Stage Docker Container Strategy

All applications use optimized multi-stage container builds:
- **`Dockerfile.backend`:** Python 3.12-slim base, non-root user execution (`uid 10001`), wheels cached via `uv`.
- **`Dockerfile.web-admin` & `Dockerfile.web-customer`:** Node.js 22 alpine, Next.js standalone output mode (`output: 'standalone'`). Image size < 180MB.

---

## 3. Zero-Downtime Deployment & Canary Releases

- **Rolling Updates:** Kubernetes / ECS performs rolling deployments with health checks (`/api/v1/health/live` and `/api/v1/health/ready`).
- **Database Migrations:** Schema migrations run in pre-deployment hooks before new application pods receive live traffic. All migrations must be backward-compatible (expand-and-contract pattern).
