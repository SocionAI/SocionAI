# Environment Configuration Matrix

**Document ID:** `ENG-CFG-001`  
**Classification:** Configuration Management & Environment Variables  
**Reference File:** `.env.example`  

---

## 1. Master Configuration Variables

| Variable Name | Required? | Default / Example | Sensitivity | Description |
| :--- | :---: | :--- | :---: | :--- |
| `ENVIRONMENT` | Yes | `development` / `production` / `sandbox` | Low | Active platform operating mode. |
| `DATABASE_URL` | Yes | `postgresql+asyncpg://user:pass@localhost:5432/db` | **High** | PostgreSQL async connection string. |
| `REDIS_URL` | Yes | `redis://localhost:6379/0` | Medium | Redis cache and Celery broker connection string. |
| `JWT_SECRET_KEY` | Yes | `crypto_generated_32_bytes_hex...` | **High** | Secret key for signing user session JWTs. |
| `AES_SECRET_KEY` | Yes | `32_byte_base64_encryption_key...` | **High** | AES-256-GCM key for encrypting OAuth tokens. |
| `GOOGLE_CLIENT_ID`| Yes | `123456789.apps.googleusercontent.com` | Medium | Google OAuth Client ID (GBP & Ads). |
| `GOOGLE_CLIENT_SECRET`| Yes | `GOCSPX-abc123xyz...` | **High** | Google OAuth Client Secret. |
| `META_APP_ID` | Yes | `123456789012345` | Medium | Meta Developer App ID (Facebook & Instagram).|
| `META_APP_SECRET` | Yes | `meta_secret_hash...` | **High** | Meta Developer App Secret. |
| `LINKEDIN_CLIENT_ID`| Yes | `86abcdef123456` | Medium | LinkedIn Marketing Developer App Client ID. |
| `LINKEDIN_CLIENT_SECRET`| Yes| `li_secret_key...` | **High** | LinkedIn Marketing Developer App Client Secret.|
| `X_API_KEY` | Yes | `x_consumer_key...` | Medium | X (Twitter) Developer API Key. |
| `X_API_SECRET` | Yes | `x_consumer_secret...` | **High** | X Developer API Secret Key. |
| `GEMINI_API_KEY` | Yes | `AIzaSy...` | **High** | Google Gemini Generative AI API Key. |
| `OPENAI_API_KEY` | Yes | `sk-proj-...` | **High** | OpenAI API Key (Fallback LLM & Embeddings). |
| `STRIPE_SECRET_KEY`| Yes | `sk_live_...` | **High** | Stripe Production/Sandbox Secret Key. |
| `STRIPE_WEBHOOK_SECRET`| Yes| `whsec_...` | **High** | Secret for verifying Stripe webhook signatures.|
| `S3_BUCKET_NAME` | Yes | `marketing-platform-media` | Medium | S3 / MinIO media storage bucket. |
| `S3_ENDPOINT_URL` | No | `http://localhost:9000` | Low | MinIO endpoint for local development. |
