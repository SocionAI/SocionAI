# Facebook Pages Discovery, Tasks & Business Mapping

- **New Pages Experience:** Classic Pages were retired by Meta; discovery targets `GET /me/accounts` returning active Page nodes with `tasks` (`ANALYZE`, `ADVERTISE`, `MODERATE`, `CREATE_CONTENT`, `MANAGE`).
- **Task Enforcement:** Publishing endpoints verify `has_create_content_task` (`CREATE_CONTENT` or `MANAGE`); comment moderation checks Page role eligibility; Page tokens are isolated per connection and encrypted at rest.
- **Business & Branch Hierarchy Mapping:** Discovered Pages map explicitly to SocionAI `Business` or `BusinessLocation` records via `meta_business_mappings` (mirroring Prompt 17 `business_integration_mappings`) using a deterministic `mapping_fingerprint` to prevent duplicate active bindings across branches.
- **Personal Profiles:** Publishing to personal Facebook user timelines has been deprecated since 2018 and is explicitly blocked in SocionAI.
