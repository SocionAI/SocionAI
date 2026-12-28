# ADR-0027: Restrict sandbox email to a validated capture transport

Date: December 1, 2026

Status: Accepted for approved audit stabilization.

## Context

EmailService previously selected SMTP solely from EMAIL_PROVIDER. DEV or sandbox
settings could inherit an external SMTP host and send real mail even when the
provider label said local_capture. A provider label cannot establish isolation.

## Decision

Development, testing, sandbox and explicit sandbox mode permit sandbox_noop or
local_capture only. Refuse ordinary SMTP in these modes. A capture connection
accepts loopback hosts or the known private Docker capture service names,
including invocation-owned backend harness names. Resolve once, validate every
resolved address and pin the connection to the approved numeric address. Reject
public, link-local, unspecified and unapproved hosts; prefer IPv4 when available
for compatibility with the native capture server.

Capture transport refuses inherited relay credentials and TLS settings. Preserve
explicit non-sandbox SMTP for governed environments. Provider failures return a
human-readable message and log only the error class, never the raw provider
response, password, OTP or recipient details. Preserve the common email delivery
audit path. Product-default email text uses SocionAI; tenant content and internal
compatibility identifiers remain unchanged.

## Verification and limits

Exercise blocked SMTP selection independently of the sandbox flag, external and
unsafe DNS results, numeric-address pinning, inherited credentials and provider
error privacy. Keep actual SMTP capture and OTP flows in the disposable backend
and browser runs. Capture tests are not proof of live delivery, provider approval
or production email configuration. No live message is sent by this change.
