# Meta Comments & Manual Moderation

- **Retrieval:** Synchronizes Page post comments (`GET /{object-id}/comments`) and Instagram media comments (`GET /{ig-media-id}/comments`) into `meta_social_comments`.
- **Supported Manual Actions (`comments:moderate`):**
  - **Manual Reply:** Facebook `POST /{comment-id}/comments` and Instagram `POST /{ig-comment-id}/replies`.
  - **Hide / Unhide:** Facebook `POST /{comment-id}?is_hidden=true|false` and Instagram `POST /{ig-comment-id}?hide=true|false`.
  - **Delete:** `DELETE /{comment-id}` where permitted by Page/IG permissions.
- **Explicit Exclusion:** Automatic / AI-generated comment replies are strictly excluded; all replies require explicit human-submitted text.
