# AI Usage, Cost Attribution & Quota Management

**Document ID:** `AI-COST-001`  
**Classification:** AI FinOps, Token Accounting & Cost Governance  
**Metering Engine:** Redis Real-Time Counters + PostgreSQL Permanent Ledger  

---

## 1. Real-Time Token Accounting Protocol

To prevent runaway billing and protect platform margins, every LLM execution logs detailed token metrics:

```mermaid
flowchart LR
    CALL["LLM API Call Complete"] --> EXTRACT["Extract Token Counts<br/>(Prompt Tokens + Completion Tokens)"]
    EXTRACT --> CALC["Calculate Cost USD<br/>(Provider Rate Card)"]
    CALC --> REDIS["Atomic Redis Increment<br/>HINCRBY tenant:tokens"]
    CALC --> DB["Async Insert to ai_generation_logs"]
    REDIS --> EVAL{"Tenant at > 80% Quota?"}
    EVAL -- Yes --> ALERT["Dispatch Webhook / In-App Alert"]
```

---

## 2. Provider Unit Economics & Rate Cards (Reference 2026)

| Model Name | Input Cost / 1M Tokens | Output Cost / 1M Tokens | Typical Post Cost (500 tokens) |
| :--- | :--- | :--- | :--- |
| **Google Gemini 1.5 Flash** | \$0.075 | \$0.30 | \$0.0001 |
| **Google Gemini 1.5 Pro** | \$1.25 | \$5.00 | \$0.0025 |
| **OpenAI GPT-4o-mini** | \$0.15 | \$0.60 | \$0.0003 |
| **OpenAI GPT-4o** | \$2.50 | \$10.00 | \$0.0050 |
| **Stability AI SDXL Image** | – | – | \$0.035 / image |

---

## 3. Granular Tenant Budget Caps

1. **Hard Budget Enforcement:** When a tenant reaches 100% of their monthly allocated token quota, generation endpoints immediately return HTTP `429 Token Quota Exceeded`.
2. **Enterprise Sub-Allocations:** In Enterprise mode, parent tenants can partition their master token pool across internal departments (e.g., North America: 60%, EMEA: 40%).
3. **Emergency Circuit Breaker:** If platform-wide AI spend spikes by more than 300% within a 1-hour window, the platform super-admin receives an emergency SMS alert and automatic concurrency throttling engages.
