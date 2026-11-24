# User Personas & Stakeholder Profiles

**Document ID:** `USER-PER-001`  
**Classification:** Product Experience & User Modeling  
**Target Applications:** Admin Web App, Customer Web App, Mobile Client  

---

## 1. Persona Matrix

```mermaid
quadrantChart
    title Technical Aptitude vs Operational Scope
    x-axis Low Technical Aptitude --> High Technical Aptitude
    y-axis Single Location Scope --> Multi-Tenant / Enterprise Scope
    "Franchise Store Manager": [0.25, 0.2]
    "Solo Business Owner": [0.35, 0.15]
    "Agency Account Manager": [0.65, 0.75]
    "Corporate Marketing Director": [0.55, 0.85]
    "Platform Operations Admin": [0.90, 0.95]
```

---

## 2. Detailed Persona Profiles

### Persona 1: "Agency Alex" — Digital Marketing Agency Account Manager
- **Context:** Works at a growth agency managing 15 restaurant and retail clients.
- **Key Pain Points:**
  - Logging in and out of 15 different Meta Business Suites and Google Business Profiles.
  - Getting timely client approval on social post drafts and review responses.
  - Spending 10+ hours at month-end copying metrics into manual spreadsheet reports.
- **Platform Needs:**
  - Single agency dashboard switching seamlessly between client brands.
  - One-click shareable post approval links for external clients.
  - Automated monthly PDF performance reports with white-label branding.
- **Primary Client:** Customer Web App.

### Persona 2: "Corporate Chloe" — Enterprise Marketing Director
- **Context:** Oversees digital presence and brand compliance for an enterprise with 200 regional branches.
- **Key Pain Points:**
  - Local managers posting off-brand content or using outdated logos.
  - Severe reputational risk from unhandled negative Google reviews at local stores.
  - Lack of centralized visibility into multi-channel marketing ROI.
- **Platform Needs:**
  - Role-based publishing workflows (Store managers draft; regional team approves).
  - Global brand asset library with pre-approved imagery and locked templates.
  - Automated negative review escalation alerts via Slack / Email / WhatsApp.
- **Primary Client:** Admin Web App & Customer Web App.

### Persona 3: "Store Manager Sam" — Local Franchise Operator
- **Context:** Runs a physical franchise store. Constantly on the move; rarely sits at a desk.
- **Key Pain Points:**
  - Doesn't have time to create social media copy from scratch.
  - Forgets to update holiday hours on Google Business Profile, leading to customer complaints.
  - Wants to reply to positive reviews quickly between serving customers.
- **Platform Needs:**
  - Fast, intuitive mobile application (iOS & Android).
  - One-tap AI review replies: "Generate polite thank you" ➔ tap Send.
  - Quick post composer with mobile camera upload.
- **Primary Client:** Customer Mobile Application (React Native + Expo).

### Persona 4: "DevOps / SecOps Dave" — Platform Super Administrator
- **Context:** Internal systems engineer responsible for platform stability, security, and tenant compliance.
- **Key Pain Points:**
  - Monitoring third-party API rate limits and preventing token expiration cascade failures.
  - Ensuring strict tenant data isolation under GDPR and SOC2 compliance.
  - Managing LLM provider costs and stopping runaway token consumption.
- **Platform Needs:**
  - System health dashboard showing Celery queue backlogs and worker latency.
  - Tenant audit logging and API key permission enforcement.
  - Granular AI budget caps per tenant with automated circuit breakers.
- **Primary Client:** Admin Web App.
