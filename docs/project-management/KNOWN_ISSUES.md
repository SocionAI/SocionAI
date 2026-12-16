# Known Issues, Constraints & Platform Limitations

**Document ID:** `PM-ISS-001`  
**Classification:** Engineering Risk & Constraint Register  
**Category:** Third-Party APIs, Host Environment, Architecture Constraints  

---

## 1. Third-Party Platform API Constraints

1. **Google Business Profile (GBP) API Access Gate (`ISSUE-001`):**
   - *Impact:* Google does not provide an official API sandbox. Production API access requires explicit business project approval from Google.
   - *Mitigation:* The platform provides a full `SandboxMockAdapter` simulating Google locations, posts, reviews, and metrics for all development, testing, and sales demos.
2. **Meta Content Publishing Rate Limits (`ISSUE-002`):**
   - *Impact:* Instagram enforces a hard limit of 50 published posts per 24 hours per account.
   - *Mitigation:* The composer and scheduler track a 24-hour rolling publish counter in Redis; posts exceeding the limit are blocked at schedule time with an explanatory message.
3. **X Platform Commercial Pricing (`ISSUE-003`):**
   - *Impact:* X API v2 Basic tier (\$100/mo) is limited to 3,000 tweets/mo; Pro tier (\$5,000/mo) is required for high-volume commercial SaaS.
   - *Mitigation:* Support Bring-Your-Own-Key (BYOK) for agency tenants or monetize X posting as a premium subscription add-on.

---

## 2. Host Development Environment Observations

1. **Windows Paging File Memory Pressure (`ISSUE-004`):**
   - *Impact:* Spawning multiple heavy PowerShell terminal processes concurrently on Windows triggers memory paging exceptions.
   - *Mitigation:* Development commands and agent workflows must prioritize lightweight, non-blocking single-process execution and direct file operations.
2. **Python Runtime & Wheel Compatibility (`ISSUE-005`):**
   - *Impact:* Some compiled C-extensions for async database drivers or Celery worker dependencies require matching Windows wheels for newer Python releases.
   - *Mitigation:* Use `uv` and `.local/venv-latest` pinned to the project `.python-version` (`Python 3.15.2`) so all contributors and CI runners share the verified runtime.
