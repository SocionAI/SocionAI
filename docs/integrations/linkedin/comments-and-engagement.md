# LinkedIn Comments, Reactions & Manual Moderation

- **Comments & Reactions Ingestion:**
  - Queries `GET /rest/socialActions/{targetUrn}/comments` and `GET /rest/socialMetadata/{entityUrn}` under `COMMENTS_VIEW` RBAC (`linkedin_comments` table).
- **Manual Moderation Only (Strict Safety Gate):**
  - Operators explicitly submit replies (`POST /rest/socialActions/{targetUrn}/comments` using the `urn:li:organization:{id}` actor URN) or deletions (`DELETE /rest/socialActions/{targetUrn}/comments/{commentId}`).
  - Automatic AI comment reply dispatch is strictly prohibited.
  - Requires Community Management API social permissions plus `ADMINISTRATOR` or `CONTENT_ADMIN` ACL role on the Organization Page.
