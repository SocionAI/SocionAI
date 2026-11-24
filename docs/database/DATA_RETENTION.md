# Data Retention, Archival & Privacy Erasure Policy

**Document ID:** `DB-RET-001`  
**Classification:** Enterprise Data Governance & Compliance Specification  
**Compliance Mandates:** GDPR (Art 17 Right to Erasure), CCPA, SOC2 Type II  

---

## 1. Data Retention Matrix by Classification

| Data Category | Retention Period | Storage Tier | Disposal / Archival Procedure |
| :--- | :--- | :--- | :--- |
| **Active Tenant Metadata** | Duration of active subscription + 90 days. | PostgreSQL Primary (Hot) | Soft-delete ➔ Hard-delete after 90-day grace period. |
| **Published Post Records** | 3 years or customer contract duration. | PostgreSQL Partition (Hot ➔ Warm) | Move to cold parquet storage in S3 after 12 months. |
| **Raw Ingested Reviews** | Duration of active subscription. | PostgreSQL Primary | Preserved for historical sentiment trending. |
| **AI Generation Prompts** | 30 days (Ephemeral privacy tier). | PostgreSQL Temporary Log | Hard-deleted automatically via nightly Celery prune task. |
| **Platform Audit Logs** | 7 years (Enterprise Compliance). | Immutable WORM S3 Bucket | Compressed, hashed, and archived; non-deletable. |
| **OAuth Credentials** | Active connection duration. | PostgreSQL AES-256-GCM Vault | Cryptographically wiped immediately upon channel disconnect. |

---

## 2. Automated GDPR "Right to be Forgotten" Pipeline

When a verified erasure request is submitted (`POST /api/v1/compliance/erasure-requests`), the automated pipeline executes:

```mermaid
sequenceDiagram
    autonumber
    actor Admin as Compliance Officer
    participant API as FastAPI Compliance API
    participant Q as Celery Retention Queue
    participant DB as PostgreSQL Database
    participant S3 as Media Object Store

    Admin->>API: Submit erasure request (User / Business / Tenant ID)
    API->>Q: Enqueue 'gdpr_erasure_job' with cryptographic audit hash
    Q->>DB: Nullify PII in user records (name, email, IP addresses)
    Q->>DB: Delete draft posts and private review commentary
    Q->>S3: Purge user-uploaded media files from asset buckets
    Q->>DB: Log completion in immutable audit register with zero PII retention
    API-->>Admin: Cryptographic Erasure Certificate generated
```

---

## 3. Database Partition Maintenance

Automated maintenance tasks run monthly via Celery Beat:
1. `create_next_month_partitions`: Creates forward tables for `publishing_logs_YYYY_MM`.
2. `detach_aged_partitions`: Detaches partitions older than 36 months and exports them to compressed Parquet files in S3 Glacier.
3. `vacuum_analyze_maintenance`: Executes routine database autovacuum to recover dead row space.
