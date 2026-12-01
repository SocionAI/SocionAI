# ADR-0016: Browser sessions use protected cookies

Date: November 30, 2026

Status: Accepted for approved audit stabilization; verification in progress.

## Context

Both portals serialized access and refresh tokens into browser local storage.
This exposed reusable credentials to scripts despite the API setting HttpOnly
cookies. Some request guards and query keys also depended on those bearer tokens.

## Decision

Web session stores persist only the selected organization identifier. Bootstrap
removes legacy token snapshots before any asynchronous session request, including
when storage quota prevents saving the safe preference. Real user state is restored
through the existing cookie-authenticated /auth/me and /auth/refresh endpoints.
Native SecureStore and the existing API response contracts remain unchanged.

Web requests include cookies and use verified user state for availability checks
and cache identities. Token fields are empty; fake bearer tokens are prohibited.
Local cookie refresh and logout operations are serialized so an earlier refresh
response cannot renew cookies after the same page completes logout. Confirmed
logout clears session state and cached user data; failed server logout remains
visible and does not falsely claim the server session ended.

## Consequences and verification

Existing browser preferences retain their organization selection but cannot
restore credentials from old local storage. Missing or expired protected cookies
require a new sign-in. Regression checks cover both stores, refresh, storage
failures, anonymous sessions, logout ordering and failed logout. Real browser
cookie behavior and complete portal workflows remain separate verification gates.
