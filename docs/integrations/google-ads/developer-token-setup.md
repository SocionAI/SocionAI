# Developer Token Setup & September 2026 Sunset Transition

## Important API Policy Change (September 9, 2026)

Google officially **sunset Google Ads API Developer Tokens on September 9, 2026**.

- **Current Model:** API eligibility, access tiers (`TEST`, `EXPLORER`, `BASIC`, `STANDARD`), and daily operation limits are enforced directly at the **Google Cloud Project** level holding your OAuth Client ID.
- **Legacy Header Behavior:** Sending a `developer-token` header is now **optional** and **ignored** by Google Ads API servers during the transition period, though future major releases will reject it outright.

## How SocionAI Handles Configuration Safely

- Platform configuration (`config.py` / `.env.example`):
  - `GOOGLE_ADS_API_VERSION` (default: `v26`)
  - `GOOGLE_ADS_PROJECT_ACCESS_LEVEL` (`TEST`, `EXPLORER`, `BASIC`, or `STANDARD`)
  - `GOOGLE_ADS_DEVELOPER_TOKEN` (optional environment-only secret for legacy transition compatibility; read strictly server-side via `os.getenv`, never persisted to tenant database rows, never logged, and never returned to frontend clients).
- When `GOOGLE_ADS_DEVELOPER_TOKEN` is populated and not a mock placeholder in live mode, the client attaches/masks it safely; when unset, SocionAI relies strictly on OAuth Bearer credentials tied to the approved Google Cloud Project.
- **Checklist for Operators Upgrading from Older Projects:**
  1. Ensure the Google Cloud Project owning `GOOGLE_CLIENT_ID` has **Google Ads API** enabled.
  2. Open **Google Cloud Console -> APIs & Services -> Google Ads API Overview** to confirm or apply for your project's access tier.
  3. Do not commit real OAuth client secrets or legacy developer tokens to Git.
