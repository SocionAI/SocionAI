# Native X API v2 Chunked Media Uploads

- Replaces deprecated `upload.twitter.com/1.1/media/upload.json` exclusively with native v2 endpoints requiring **`media.write`** + `tweet.write`:
  1. `POST /2/media/upload/initialize` (`total_bytes`, `media_type`, `media_category`)
  2. `POST /2/media/upload/{id}/append` (`<= 5 MB` chunks, `segment_index`)
  3. `POST /2/media/upload/{id}/finalize`
  4. `GET /2/media/upload?command=STATUS&media_id={id}` (async video/GIF status polling)
- Direct client S3 upload URLs (`POST /media/presign-upload`) and SSRF-validated HTTPS sources (`POST /media/register`) ensure no large binary streams route through FastAPI workers.
