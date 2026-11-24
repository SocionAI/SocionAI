# Sample User Story: AI Omnichannel Post Scheduling

### `PUB-001`: Omnichannel Post Scheduling with AI Customization
- **User Story:** As an Agency Account Manager (Agency Alex), I want to compose a single post concept and have the AI generate platform-specific caption variants for Google Business Profile, Instagram, and LinkedIn so that I can schedule a multi-channel campaign in under 5 minutes without manual re-formatting.
- **Target Persona:** Agency Alex (`docs/product/USER_PERSONAS.md`)
- **Target Horizon:** MVP
- **Acceptance Criteria:**
  - [ ] **Given** a user has selected GBP and Instagram as target channels, **When** they click "Generate AI Variants", **Then** the system returns tailored copy conforming to GBP character limits (no hashtags) and Instagram guidelines (10-20 relevant hashtags).
  - [ ] **Given** an approved post variant with scheduled timestamp in the future, **When** the scheduled time arrives, **Then** Celery worker dispatches the publish task and updates post status from `SCHEDULED` to `PUBLISHED`.
- **Dependencies:** `AI-001` (Prompt Interpolation), `CHAN-001` (OAuth Channel Handshake).
