# ADR-008: saga and one-database recovery

- Status: accepted
- Date: 2026-12-05
- Supersedes: ADR-007

## Context

Booking and payment are separate resources. Long-lived two-phase transactions
hold database locks and depend on coordinator recovery. P12c uses a pending
reservation saga, explicit compensations, a durable outbox and version vectors.

## Decision

Hotel holds a room with Pending, payment is attempted, then confirmation or
compensation records the final state. Outbox notes and email note IDs survive
process restarts. A saga run is resumed only when the application starts.

## Consequences

Recovery is best-effort and not continuous. No outbox or email cleanup job
exists, so rows grow until operators add retention. `HOTEL_QUEUE_*` variables
are not read. Pending stuck runs and prepared transactions require explicit
operator investigation.

The saga avoids coordinator locks but temporary inconsistency is visible.
Compensations can be refused, for example by a closed card.

## Rejected

Two-phase commit alone: it holds resources across the network and leaves locks
when the coordinator crashes.

One database for all state: simpler atomicity, but card and booking domains
would lose independent availability and audit boundaries.
