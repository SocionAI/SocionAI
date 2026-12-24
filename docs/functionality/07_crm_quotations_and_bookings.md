# 07. CRM, Quotations, Invoices & Bookings

**Backend:** `apps/backend/app/modules/crm/` & `apps/backend/app/modules/ecosystem/` (Migration `20261225_0039`)

## Key Capabilities
- **Lead Automation:** `CrmLeadRoutingRule` (`/api/v1/ecosystem/crm/routing-rules`), `CrmLeadScoringRule`, and `CrmLeadCaptureForm`.
- **Sales Quotes & Invoices:** `CustomerQuotation` (`/api/v1/ecosystem/crm/quotations`) and `CustomerInvoice`.
- **Embeddable Booking Widgets & Calendar Sync:** `BookingWidgetConfig` (`/api/v1/ecosystem/bookings/widgets`) and `CalendarSyncConfig`.
- **Tax & Refunds:** `TaxRate` (`/api/v1/ecosystem/billing/tax-rates`) and `Refund` (`billing_refunds`), plus reference localization tables (`reference_countries`, `reference_currencies`, `reference_languages`).
