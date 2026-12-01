# ADR-0017: Complete OAuth returns through the authenticated browser

Date: November 30, 2026

Status: Accepted for approved audit stabilization; live-provider verification remains gated.

## Context

The customer portal selected /integrations/callback as its provider return URI,
but that page did not exist. Sandbox connections bypassed the missing browser
step, so their success did not establish that live authorization could complete.

## Decision

The return page restores the protected-cookie session and uses the existing
permission and tenant checks on the API. Initiation saves short-lived correlation
metadata under SHA256(state), including the initiating user, organization,
provider, return URI and expiry. It saves no access token, refresh token,
authorization code or PKCE verifier. Duplicate browser effects share one operation.
The page removes its query immediately and displays fixed recovery messages.

A protected POST at /api/v1/integrations/oauth/callback/{provider_id} accepts
OAuthCallbackRequestDTO as JSON with an idempotency key. State and authorization
codes are absent from the new API request URL and referrer. The legacy GET stays
compatible. Both methods retain the existing user, tenant, provider, expiry and
replay checks. The state row is locked during consumption so concurrent callbacks
cannot independently exchange the same authorization state.

A non-secret completion notice refreshes the original workspace through a storage
event, including when the provider window was opened without an opener. The
browser correlator is additional protection; server state and permissions remain
authoritative.

## Verification boundaries

Helper and component tests cover denial, expiry, invalid storage, identity and
organization mismatch, duplicate effects, completion and error recovery. Protected
POST validation and legacy behavior have focused tests. The concurrent sandbox
E2E case and actual browser routes require fresh images and bundles. A successful
sandbox or simulated provider response does not establish live-provider support;
credentials, registered return URIs, granted scopes and provider approval still
require separate verification. No live authorization or publishing is performed
by this stabilization work.

Authorization reserves its popup synchronously, disowns the opener and navigates
through a link in the reserved document with explicit `noreferrer` and
`referrerPolicy=no-referrer`. A dynamically added meta tag alone does not establish
the navigation policy. Actual browser checks verify the empty destination
referrer and safe recovery for blocked or closed windows. See
[the browser referrer-policy contract](https://developer.mozilla.org/en-US/docs/Web/API/HTMLAnchorElement/referrerPolicy).
