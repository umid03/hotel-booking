# Two databases

## A: separate commits, R901

| Lahza | Hotel | Payments |
| --- | --- | --- |
| First transaction | R901 inserted and committed | Omar's -120 update and payment insert left uncommitted |
| Hotel inspection | R901 deleted as compensation | None committed |
| Final result | R901 absent | Omar balance 500.00, payment count 0 |

The compensation manually removed R901, showing that independent commits can
leave temporarily and permanently inconsistent state.

## B: two-phase commit, R902

| Lahza | Hotel | Payments |
| --- | --- | --- |
| PREPARE | `booking-R902` prepared | `payment-R902` prepared |
| Decision | `R902 = commit` written | Same commit decision |
| Final commit | `COMMIT PREPARED booking-R902` | `COMMIT PREPARED payment-R902` |
| Final result | R902 confirmed | Omar balance 380.00, R902 payment 120.00 |

Both `pg_prepared_xacts` tables became empty after final commit.

## 3: crash after PREPARE

After sending Maya's `maya-r7.json`, the app called `os._exit(1)` after both
PREPARE operations. It left `booking-R109` in the hotel database and
`payment-R109` in the payments database. Maya's visible base balance remained
260.00 before the prepared payment was committed.

Omar's `omar-r7.json` request waited on the hotel lock with no timeout. The
hotel lock holder was a prepared transaction with a null PID, and the payment
database also held locks for `payment-R109`. After writing `R109 = commit`,
`COMMIT PREPARED` was run in both databases.

Maya's R109 reservation became visible, Maya's balance became 20.00, Omar's
repeated R7 request returned 409, and both `pg_prepared_xacts` tables became
empty.
