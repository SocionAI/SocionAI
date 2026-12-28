# ADR 0035 — Platform-authored Customer blog

- **Status:** Accepted for local implementation; not deployed
- **Date:** 2026-12-27

## Decision

Use the existing CMS module but keep blog publication separate from managed pages. Store public article fields in an explicitly published snapshot so saving a draft never changes what readers see. Anonymous list and detail calls only read published content; unknown and unpublished slugs are indistinguishable. The first release renders bounded plain-text paragraphs, not authored HTML, embeds, or media. Only a known, explicitly authorized platform role can save or publish.

Customer web is the canonical public reader. Customer Android and iOS can open it via a configured Customer web origin without sending session information. Partner authoring and tenant publishing are out of scope. Newsletter consent and delivery are separate; no sending is enabled by this change.

## Consequences

Draft and live content are independent. An Admin web editor is the initial authoring surface; native reading beyond the canonical web link is deferred. The blog schema must be applied in an approved environment before database-backed preview; no existing data or volumes need to be removed.
