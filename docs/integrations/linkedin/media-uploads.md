# LinkedIn Multi-Step Media Uploads & S3 Pre-Signing

1. **Client Direct Staging (`POST /api/v1/integrations/linkedin/media/presign-upload`):** Issues an AWS SigV4 S3/MinIO pre-signed upload URL after validating LinkedIn MIME, byte size, video duration, and document page bounds. Binary streams never pass through FastAPI API pods.
2. **LinkedIn REST Asset Registration Protocol:**
   - **Images (`/rest/images?action=initializeUpload`):** Initializes upload for owner URN, transfers binary bytes via HTTPS `PUT`, returns `urn:li:image:{id}`.
   - **Documents (`/rest/documents?action=initializeUpload`):** Initializes upload for PDF/PPT/PPTX/DOC/DOCX, uploads binary via `PUT`, returns `urn:li:document:{id}`.
   - **Videos (`/rest/videos?action=initializeUpload`):** Initializes chunk instructions, executes part `PUT` transfers, and invokes `POST /rest/videos?action=finalizeUpload` before referencing `urn:li:video:{id}` in `/rest/posts`.
