# Privacy Architecture & Data Minimization

**Document ID:** `COMP-PRIV-001`  
**Classification:** Privacy Engineering & PII Protection Standards  
**Scope:** Client Data, End-Customer Reviews, AI Processing Privacy  

---

## 1. Privacy-by-Design Architecture

```mermaid
flowchart TD
    INBOUND["Inbound External Data<br/>(Reviews, Comments, Form Submissions)"] --> DETECT["Automated PII Detector<br/>Regex & Named Entity Recognition (NER)"]
    DETECT --> CLASSIFY{"Data Classification"}
    CLASSIFY -- Direct PII (Email, Phone, CC) --> MASK["Pseudonymize & Mask<br/>(e.g., j***@domain.com)"]
    CLASSIFY -- Public Business Data --> STORE["Store in PostgreSQL (RLS Protected)"]
    MASK --> STORE
    STORE --> AI_INGRESS["AI Pipeline Ingress"]
    AI_INGRESS --> AI_AGREEMENT["Zero Data Retention AI Contract<br/>(Enterprise API models do not train on customer data)"]
```

---

## 2. AI Model Privacy Guarantees

To ensure enterprise customer confidentiality:
1. **Zero Data Training Clause:** All commercial LLM agreements (Google Cloud Vertex AI / Gemini API, OpenAI Enterprise, Anthropic Commercial) stipulate that customer data and prompts are **never** used to train foundation models.
2. **Ephemeral Prompt Logs:** Prompts containing customer campaign drafts are scrubbed and permanently deleted after 30 days.
3. **Tenant-Isolated Embeddings:** RAG vectors generated for brand voice matching are partitioned strictly by `tenant_id` and cannot be accessed across tenant boundaries.

---

## 3. Privacy Request Operations (DSR)

Customers can exercise Data Subject Rights (DSR) via self-service or admin APIs:
- `GET /api/v1/compliance/export`: Generates a machine-readable JSON archive of all tenant records.
- `POST /api/v1/compliance/erasure`: Enqueues an irreversible cryptographic purge of all associated tenant records and media assets.
