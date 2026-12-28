# Model Context Protocol (MCP) Integration Plan & Security Architecture

**Document ID:** `ARCH-MCP-2026-001`  
**Classification:** Enterprise Developer Tooling & Integration Architecture  
**Primary Environment:** Google Antigravity IDE  
**Protocol Standard:** Model Context Protocol (MCP) Open Specification  
**Deployment State:** Planning & Evaluation (**Servers Uninstalled / Disabled by Default**)  

---

## 1. Executive Summary & Architectural Scope

The **Model Context Protocol (MCP)** provides a secure, standardized interface for AI coding agents to connect to local tools, databases, design assets, and cloud developer platforms.

This document establishes the enterprise evaluation, least-privilege security architecture, and operational rollout plan for eight (8) MCP candidate servers. To prevent supply chain exposure and unauthorized data exfiltration, all servers are evaluated against strict enterprise criteria:
- **Zero Production Credentials:** MCP servers must never connect to live production databases or production customer tenants.
- **Strict Read-Only Enforcement:** Database and monitoring servers must operate with read-only database roles and restricted API tokens.
- **Path Sandboxing:** Filesystem servers must be scoped strictly to the project workspace directory (`d:\GitHub\rakshakar\SocionAI`).
- **Zero Unsolicited Activation:** All MCP server definitions are provided in a disabled template (`.agents/mcp_config.example.json`) requiring manual operator enablement.

---

## 2. Comparative Evaluation Matrix of Candidate MCP Servers

| MCP Candidate | Maintainer | License | Auth Method | Execution Mode | Risk Tier | Maintenance Status | Recommended Phasing |
| :--- | :--- | :--- | :--- | :--- | :---: | :---: | :--- |
| **1. GitHub MCP** | Anthropic / MCP Core | MIT | Fine-Grained PAT | Local STDIO ➔ Remote API | 🟡 Medium | Active / Official | Phase 2 (Monorepo) |
| **2. Context7 MCP** | Upstash | Apache 2.0 | Optional API Key | Local STDIO ➔ Remote Index | 🟢 Low | Active | Phase 2 (Dev Speed) |
| **3. Playwright MCP** | Community / Microsoft | MIT | None (Local Browser) | Local STDIO + Headless Browser | 🟡 Medium | Active | Phase 4 (E2E Testing) |
| **4. PostgreSQL MCP** | Anthropic / MCP Core | MIT | Read-Only DB URI | Local STDIO ➔ Local Container | 🔴 High (Write) / 🟢 Low (RO) | Active / Official | Phase 3 (DB Validation)|
| **5. Filesystem MCP** | Anthropic / MCP Core | MIT | OS Permissions | Local STDIO (Sandboxed Path) | 🔴 High (Unscoped) / 🟢 Low (Scoped)| Active / Official | Phase 2 (Monorepo) |
| **6. Figma MCP** | Figma / Community | MIT | Personal Access Token | Local STDIO ➔ Figma REST API | 🟢 Low | Active | Phase 4 (UI/UX Parity) |
| **7. Google Cloud MCP** | Google Cloud / Community | Apache 2.0 | Application Default (ADC) | Local STDIO ➔ Google APIs | 🔴 High (Admin) / 🟡 Med (Viewer) | Active | Phase 7 (Cloud Deploy) |
| **8. Sentry MCP** | Sentry / MCP Core | MIT | Scoped User Auth Token | Local STDIO ➔ Sentry REST API | 🟢 Low | Active | Phase 6 (Observability) |

---

## 3. Deep-Dive Candidate Evaluations

### 3.1 GitHub MCP Server (`@modelcontextprotocol/server-github`)
- **Official Repository:** `https://github.com/modelcontextprotocol/servers/tree/main/src/github`
- **Documentation:** `https://github.com/modelcontextprotocol/servers`
- **Maintainer:** Anthropic / Model Context Protocol Core Team.
- **Installation:** `npx -y @modelcontextprotocol/server-github`
- **Authentication:** GitHub Personal Access Token via `GITHUB_PERSONAL_ACCESS_TOKEN` environment variable.
- **Available Tools:** `search_repositories`, `create_or_update_file`, `get_file_contents`, `create_pull_request`, `list_commits`, `create_issue`, `get_issue`.
- **Security Risks:** Write permissions enable committing code or opening PRs. A leaked PAT compromises source code.
- **Required Permissions:** Fine-grained PAT scoped strictly to `Social_Media_Tool` repository with `Contents: Read/Write` (or Read-only), `Pull Requests: Read/Write`, `Issues: Read/Write`.
- **Execution:** Local STDIO process communicating with remote GitHub REST API.
- **Status & License:** Active reference implementation; MIT License; Free (standard API limits).

---

### 3.2 Context7 Documentation MCP Server (`@upstash/context7-mcp`)
- **Official Repository:** `https://github.com/upstash/context7`
- **Documentation:** `https://upstash.com/docs/context7`
- **Maintainer:** Upstash.
- **Installation:** `npx -y @upstash/context7-mcp`
- **Authentication:** Public free tier requires no token; optional `CONTEXT7_API_KEY` for higher rate limits.
- **Available Tools:** `search_docs`, `get_library_docs`, `query_context`.
- **Security Risks:** Low. Pure documentation retrieval. Outbound network traffic is limited to public documentation indices.
- **Required Permissions:** None. Zero access to local repository files or customer databases.
- **Execution:** Local STDIO process querying Upstash managed documentation vector index.
- **Status & License:** Active; Apache 2.0 License; Free tier available.

---

### 3.3 Playwright MCP Server (`@executeautomation/playwright-mcp-server`)
- **Official Repository:** `https://github.com/executeautomation/mcp-playwright`
- **Documentation:** `https://github.com/executeautomation/mcp-playwright#readme`
- **Maintainer:** ExecuteAutomation / Playwright Community.
- **Installation:** `npx -y @executeautomation/playwright-mcp-server`
- **Authentication:** None. Drives a local Chromium browser instance.
- **Available Tools:** `playwright_navigate`, `playwright_screenshot`, `playwright_click`, `playwright_fill`, `playwright_evaluate`.
- **Security Risks:** If directed to malicious external websites, the browser could execute arbitrary JavaScript or leak local development cookies.
- **Required Permissions:** Local OS process spawning and network access to `localhost` (`http://localhost:3000`, `http://localhost:3001`).
- **Execution:** Local STDIO driving a local headless browser.
- **Status & License:** Active; MIT License; Free.

---

### 3.4 PostgreSQL MCP Server (`@modelcontextprotocol/server-postgres`)
- **Official Repository:** `https://github.com/modelcontextprotocol/servers/tree/main/src/postgres`
- **Documentation:** `https://github.com/modelcontextprotocol/servers`
- **Maintainer:** Anthropic / Model Context Protocol Core Team.
- **Installation:** `npx -y @modelcontextprotocol/server-postgres <database_url>`
- **Authentication:** Database connection string passed via command argument or environment variable.
- **Available Tools:** `query` (executes raw SQL queries against the bound database).
- **Security Risks:** **CRITICAL if unconstrained.** Running with superuser credentials allows accidental `DROP TABLE`, destructive `DELETE`, or bypass of Row-Level Security (RLS).
- **Mandatory Least-Privilege Safeguard:**
  Must connect strictly to a **dedicated read-only user (`marketing_ro`)** on the local Docker development container:
  ```sql
  CREATE USER marketing_ro WITH PASSWORD 'dev_ro_password_only';
  GRANT CONNECT ON DATABASE marketing_platform TO marketing_ro;
  GRANT USAGE ON SCHEMA public TO marketing_ro;
  GRANT SELECT ON ALL TABLES IN SCHEMA public TO marketing_ro;
  ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO marketing_ro;
  ```
- **Execution:** Local STDIO process connecting to local PostgreSQL port (`localhost:5432`). Never connect to production databases.
- **Status & License:** Active reference implementation; MIT License; Free.

---

### 3.5 Filesystem MCP Server (`@modelcontextprotocol/server-filesystem`)
- **Official Repository:** `https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem`
- **Documentation:** `https://github.com/modelcontextprotocol/servers`
- **Maintainer:** Anthropic / Model Context Protocol Core Team.
- **Installation:** `npx -y @modelcontextprotocol/server-filesystem <allowed_directory>`
- **Authentication:** Inherits OS process file system privileges.
- **Available Tools:** `read_file`, `write_file`, `list_directory`, `move_file`, `get_file_info`.
- **Security Risks:** Mounting at system root (`C:\` or `/`) exposes user SSH keys (`~/.ssh`), credentials (`~/.aws`), and OS system files.
- **Mandatory Path Sandboxing:**
  The server argument must strictly restrict execution to the repository workspace path:
  ```json
  "args": ["-y", "@modelcontextprotocol/server-filesystem", "d:\\GitHub\\rakshakar\\SocionAI"]
  ```
- **Execution:** Local STDIO process sandboxed to the project directory.
- **Status & License:** Active reference implementation; MIT License; Free.

---

### 3.6 Figma MCP Server (`@modelcontextprotocol/server-figma`)
- **Official Repository:** `https://github.com/modelcontextprotocol/servers/tree/main/src/figma`
- **Documentation:** `https://github.com/modelcontextprotocol/servers`
- **Maintainer:** Anthropic / Model Context Protocol Core Team.
- **Installation:** `npx -y @modelcontextprotocol/server-figma`
- **Authentication:** Figma Personal Access Token via `FIGMA_ACCESS_TOKEN`.
- **Available Tools:** `get_file`, `get_comments`, `post_comment`.
- **Security Risks:** Access to proprietary brand design files and wireframe specifications.
- **Required Permissions:** Read-only Figma Personal Access Token scoped to specific marketing project files.
- **Execution:** Local STDIO process querying Figma Cloud REST API.
- **Status & License:** Active; MIT License; Free (requires Figma account).

---

### 3.7 Google Cloud MCP Server (`@google-cloud/mcp` / Community Tools)
- **Official Repository:** `https://github.com/GoogleCloudPlatform/mcp-server`
- **Documentation:** `https://cloud.google.com/docs`
- **Maintainer:** Google Cloud Platform / Community.
- **Installation:** `npx -y @google-cloud/mcp`
- **Authentication:** Google Cloud Application Default Credentials (ADC) or Service Account key.
- **Available Tools:** `gcp_list_instances`, `gcp_get_logs`, `pubsub_list_topics`, `gcp_deploy_status`.
- **Security Risks:** Over-permissioned credentials could modify production firewalls, deploy compute instances, or access customer storage buckets.
- **Required Permissions:** Local development service account with strictly read-only IAM roles: `roles/monitoring.viewer`, `roles/logging.viewer`, `roles/pubsub.viewer`. Zero write or admin permissions.
- **Execution:** Local STDIO process communicating with Google Cloud APIs.
- **Status & License:** Active; Apache 2.0 License; Free (standard GCP API limits).

---

### 3.8 Sentry MCP Server (`@modelcontextprotocol/server-sentry`)
- **Official Repository:** `https://github.com/modelcontextprotocol/servers/tree/main/src/sentry`
- **Documentation:** `https://docs.sentry.io/api/`
- **Maintainer:** Model Context Protocol Core Team / Sentry.
- **Installation:** `npx -y @modelcontextprotocol/server-sentry`
- **Authentication:** Sentry User Auth Token via `SENTRY_AUTH_TOKEN`.
- **Available Tools:** `get_issue`, `list_issues`, `get_event`, `list_events`.
- **Security Risks:** Error stack traces in Sentry could inadvertently reveal unmasked environment variables or database connection strings if PII scrubbing is disabled.
- **Required Permissions:** Sentry token restricted to `event:read`, `org:read`, `project:read`. Restricted strictly to development/staging Sentry projects.
- **Execution:** Local STDIO process communicating with Sentry REST API.
- **Status & License:** Active; MIT License; Free tier available.

---

## 4. Step-by-Step Installation & Setup in Google Antigravity IDE

```mermaid
flowchart TD
    STEP1["1. Copy Template<br/>cp .agents/mcp_config.example.json .agents/mcp_config.json"] --> STEP2["2. Configure Local Secrets<br/>Set environment variables in .env (never in JSON)"]
    STEP2 --> STEP3["3. Create Read-Only Postgres Role<br/>Execute marketing_ro user creation on local DB"]
    STEP3 --> STEP4["4. Toggle Needed Server<br/>Change 'disabled': false for target server"]
    STEP4 --> STEP5["5. Restart / Reload Session in Antigravity IDE"]
    STEP5 --> STEP6["6. Test Tool Discovery<br/>Verify tools appear in Antigravity MCP catalog"]
```

### Detailed Setup Instructions:
1. **Prepare Workspace Config:**
   Copy the example configuration file to the active configuration path:
   ```powershell
   Copy-Item .agents/mcp_config.example.json .agents/mcp_config.json
   ```
   *(Note: `.agents/mcp_config.json` is ignored by Git in `.gitignore` to prevent secret leaks).*

2. **Configure Environment Variables:**
   Add required tokens to your local `.env` file (never commit them to version control):
   ```ini
   GITHUB_PERSONAL_ACCESS_TOKEN=ghp_example_token_here
   FIGMA_ACCESS_TOKEN=figd_example_token_here
   SENTRY_AUTH_TOKEN=sntryu_example_token_here
   ```

3. **Provision Local Read-Only Database Account:**
   Ensure PostgreSQL MCP cannot execute destructive SQL by creating a read-only role on the local Docker container:
   ```powershell
   docker exec -it infrastructure-db-1 psql -U postgres -d marketing_platform -c "
     CREATE USER marketing_ro WITH PASSWORD 'dev_ro_password_only';
     GRANT CONNECT ON DATABASE marketing_platform TO marketing_ro;
     GRANT USAGE ON SCHEMA public TO marketing_ro;
     GRANT SELECT ON ALL TABLES IN SCHEMA public TO marketing_ro;
     ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO marketing_ro;
   "
   ```

4. **Selectively Enable Target Server:**
   In `.agents/mcp_config.json`, change `"disabled": true` to `"disabled": false` **only for the specific server you require** for the active sprint.

5. **Reload Antigravity IDE:**
   Restart the Antigravity IDE session. In chat, type `/tools` or check the MCP tool pane to verify that the server's tools are discovered and active.
