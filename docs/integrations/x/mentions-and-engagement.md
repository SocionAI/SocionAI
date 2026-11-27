# Mentions Inbox, Conversations & Manual Engagement

- Incremental mentions sync (`GET /2/users/:id/mentions` with `since_id`) and conversation thread retrieval (`conversation_id`).
- Strict **manual-only** moderation (`COMMENTS_MODERATE` RBAC):
  - Operator reply via `POST /mentions/{id}/reply`.
  - Manual Like / Unlike (`POST`/`DELETE /2/users/:id/likes`) & Repost / Unrepost (`POST`/`DELETE /2/users/:id/retweets`).
- Automated reply bots, bulk liking, or follow automation are strictly prohibited.
