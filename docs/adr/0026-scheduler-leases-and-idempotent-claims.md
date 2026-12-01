# ADR-0026: Coordinate scheduled dispatch and claim campaign transitions

Date: December 1, 2026

Status: Accepted for the approved single-Redis DEV topology; remote rollout remains gated.

## Context

Celery's default persistent scheduler coordinates only its own local schedule
file. Independent beat processes can enqueue the same sweep. Campaign lifecycle
queries previously selected due rows without locking and could create duplicate
history or budget-alert records under overlapping tasks or redelivery.

## Decision

Select app.core.scheduler:LeaseScheduler through the shared Celery configuration.
A random owner token acquires a 30-second environment-scoped Redis lease with an
atomic conditional write. Renewal and release compare ownership atomically.
Every tick and publication rechecks authority; unavailable Redis pauses dispatch.
Ticks are bounded to five seconds. Health verifies an unexpired lease, and native
checks additionally bind it to the exact owned process ID and hostname. Compose
beat health uses this lease instead of PID-file existence.

Keep the existing persistent schedule and task interfaces. Claim due scheduled,
completing and budget rows in their existing tenant transaction with FOR UPDATE
SKIP LOCKED. Refresh budget flags when claiming rows already in the identity map.
Commit status/activity changes together; redelivery observes the completed claim
and produces no duplicate transition. Existing publishing locks and stable
idempotency keys remain in place.

## Guarantees and limits

This is a single-authority Redis lease, not a quorum Redlock implementation or an
exactly-once delivery promise. Redis failover, process suspension and broker
redelivery still require idempotent worker effects. No new infrastructure or
package is introduced. Replicated production coordination and failover testing
remain separate release obligations; do not claim them from a local lease test.

Focused regressions must cover standby exclusion, lease loss, owner-only cleanup,
process-bound health and failure privacy. Disposable Redis and restricted-role
PostgreSQL tests must verify expiry/handoff and overlapping campaign activation,
completion and budget sweeps with redelivery. No live marketing action is needed.

## Primary references

- [Celery periodic-task schedulers](https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html)
- [Redis lock ownership and failover limits](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/)
