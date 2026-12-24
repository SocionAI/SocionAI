# 06. Customer Support, Knowledge Base, Health & Loyalty

**Backend:** `apps/backend/app/modules/engagement/` (Migration `20261217_0038`)  
**UI:** `EngagementOpsPanel.tsx` (`customer-portal`), `AdminEngagementOpsSection.tsx` (`admin-portal`), `CustomerMobileApp`

## Key Capabilities
- **Support Tickets & Threaded Replies:** `SupportTicket` and `SupportTicketMessage` (`/api/v1/engagement/tickets`).
- **Knowledge Base:** `KnowledgeBaseArticle` (`/api/v1/engagement/kb`) for self-service help articles.
- **Customer Health & Loyalty:** `CustomerHealthScore` (`/api/v1/engagement/health-scores`) and `CustomerLoyaltyLedger` (`/api/v1/engagement/loyalty`) with RLS tenant isolation.
