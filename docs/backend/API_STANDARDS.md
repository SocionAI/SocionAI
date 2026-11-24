# API Standards & Contract Specification

**Document ID:** `BACKEND-API-2026-001`  
**Classification:** RESTful API Design Standard  
**Protocol:** RESTful JSON over HTTPS (OpenAPI 3.1)  

---

## 1. URI Conventions & Versioning

- All API endpoints are versioned under `/api/v1/`.
- System-level container probes (`/health`, `/health/live`, `/health/ready`) are mounted at root level for orchestrator convenience.
- Resource identifiers use kebab-case plural nouns (e.g., `/api/v1/jobs/sample`, `/api/v1/publishing/posts`).

---

## 2. Standard Response Envelope

Every successful API response returns the standard envelope:

```json
{
  "success": true,
  "data": { ... },
  "meta": {
    "request_id": "req_uuid4"
  }
}
```

---

## 3. RFC 7807 Error Response Envelope

Every API error conforms to RFC 7807 problem details:

```json
{
  "success": false,
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "The requested entity could not be found.",
    "details": {},
    "request_id": "8fa538e1-9556-42dc-bd53-066b02660aa8"
  }
}
```

---

## 4. Standard HTTP Status Codes

- `200 OK`: Successful read or update.
- `201 Created`: Successful resource creation.
- `202 Accepted`: Asynchronous task accepted for Celery background processing.
- `400 Bad Request`: Malformed payload syntax.
- `404 Not Found`: Resource does not exist.
- `422 Unprocessable Content`: Pydantic schema validation failure.
- `500 Internal Server Error`: Unhandled server error.
- `503 Service Unavailable`: Readiness probe failure (DB or Redis unavailable).
