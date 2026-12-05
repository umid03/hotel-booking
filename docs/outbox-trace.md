# Outbox trace

## Step 1

- Before a slow email: `accepted=1`, `completed=0`.
- After process restart: stats counters reset to zero; R101 remains Confirmed.
- Hotel R101 remains in PostgreSQL and Maya balance remains 260.00. No email delivery state exists yet; the only fact is that the booking still needs email. The system knows nothing about "email owed" because the in-process queue has no durable record.

## Step 2

- Outbox and relay run the publish-before-mark sequence.
- A crash before mark may publish a note twice; email deduplication uses `emails.note_id`.
- Broker state: Redis Streams notes, consumer group email, append-only broker.
