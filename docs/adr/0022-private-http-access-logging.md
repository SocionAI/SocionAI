# ADR-0022: Omit query strings from server HTTP access logs

Date: December 1, 2026

Status: Accepted for approved audit stabilization.

## Context

The protected JSON OAuth callback avoids putting credentials in API request URLs,
but a legacy GET callback remains supported. Uvicorn's default access logger
formats the complete request target, including query values, independently of
the application's path-only request middleware. Sanitizing exported test reports
does not protect the original server log stream.

## Decision

Install an idempotent filter on the server access logger before its handlers
format requests. Omit the entire query string while retaining the client,
method, encoded path, HTTP version and response status. Apply this to successful
and rejected requests in every environment. Do not disable normal access logs.

Unexpected access-record formats fail closed instead of emitting unknown request
contents or crashing the formatter. Application request scope and query values
remain unchanged, including OAuth state verification and code exchange.

Reverse proxies and managed ingress have independent access logs. Their logging
configuration requires separate verification for the selected deployment target;
this application filter does not establish that external boundary's safety.

## Verification

Use the installed Uvicorn request-target builder and access formatter to check
actual log emission, encoded paths, rejected responses, requests without query
strings, repeated configuration and malformed records. Confirm the original ASGI
query bytes remain available to the application. Fresh backend and isolated
service checks remain required before closing the finding.
