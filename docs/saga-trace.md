# Saga trace

## Step 3

| Case | Hotel state | Payments state | HTTP |
| --- | --- | --- | --- |
| Maya good | Confirmed/done | c-R101 charged 240 | 201 |
| Ali declined | no reservation | balance 100 | 402 |
| Room withdrawn | Cancelled/compensated | refund when charge exists | 409 |
| Card closed | Pending/stuck | charge unconfirmed | 503 |

## Step 4

Crash recovery is application-start recovery. A run that remains Pending is
reconciled once, but no cleanup job is installed.
