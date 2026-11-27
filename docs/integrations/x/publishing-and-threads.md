# Publishing & Sequential Thread Orchestration

- Supports `SINGLE`, `MEDIA`, `REPLY`, `QUOTE`, and ordered `THREAD` campaigns (`POST /2/tweets`, `DELETE /2/tweets/:id`).
- Validates `280`-char standard vs `25,000`-char X Premium text budgets with 23-char `http(s)://...` URL weighting.
- Thread segments chain sequentially (`in_reply_to_tweet_id`); partial failures transition cleanly to `PARTIALLY_FAILED` and resume safely via `POST /posts/{id}/retry` without duplicating already-published tweets.
- Post editing after publication returns `422 UNSUPPORTED_PROVIDER_OPERATION`.
