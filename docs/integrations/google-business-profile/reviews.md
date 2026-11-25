# Google Business Profile — Reviews & Reply Management

---

## 1. Official Endpoints Used (My Business API v4)

Google Business Profile reviews and owner replies continue to run on the v4 surface (`https://mybusiness.googleapis.com/v4/`):
- **Sync Reviews:** `GET /v4/{v4_location_path}/reviews?pageSize=50&orderBy=updateTime desc` (`POST /reviews/sync`)
- **Create / Update Reply:** `PUT /v4/{v4_review_name}/reply` (`PUT /reviews/{review_id}/reply`)
- **Delete Owner Reply:** `DELETE /v4/{v4_review_name}/reply` (`DELETE /reviews/{review_id}/reply`)

## 2. RBAC, Verification & Strict Policy Guardrails

- Viewing reviews requires `reviews:view`; replying or deleting an owner reply requires `reviews:reply` and optionally enforces Prompt 15 quota `gbp.reviews.reply`.
- Replying to reviews on unverified or suspended locations is blocked (`403 LOCATION_NOT_VERIFIED`).
- **No Auto-Reply:** Prompt 18 strictly provides manual reply creation, editing, and deletion workflows (no AI review auto-reply).
- **Customer Review Deletion Unsupported:** `DELETE /api/v1/integrations/google-business-profile/reviews/{review_id}` intentionally rejects calls with `400 UNSUPPORTED_OPERATION` because Google does not permit deleting customer reviews via API.
