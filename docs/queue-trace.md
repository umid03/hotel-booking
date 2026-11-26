# The confirmation email, taken out of the request

## What the email was costing the guest

The confirmation email was sent inside the booking request, with the sender
made as slow as a real mail server (`HOTEL_EMAIL_SECONDS=1`). Thirty bookings,
one after another:

```text
Accepted: 30
Rejected: 0
Slowest booking: 1.12 s
Total: 32.3 s

GET /stats
{"cacheHits":0,"cacheMisses":0,"databaseQueries":60,"searches":0}
```

The booking itself takes a few milliseconds. The rest of every request is the
guest waiting for a mail server to report on a room that is already theirs.

## With a queue in front of the sender

The same one-second sender, now behind a queue with one background worker. One
booking over HTTP:

```text
{"notification_failed":false,"reservation_id":"R133","status":"Confirmed"}
status=201 time=0.090299s
{"cacheHits":0,"cacheMisses":0,"databaseQueries":2,"notificationsAccepted":1,"notificationsCompleted":0,"notificationsQueued":0,"notificationsRejected":0,"searches":0}
```

The request no longer waits for the mail server. The worker had already taken
the confirmation, so it was in flight rather than queued. Two seconds later,
`notificationsAccepted=1`, `notificationsCompleted=1`, and
`notificationsQueued=0`. `QueuedNotificationSender` keeps the
`NotificationSender` contract, so `BookingService` did not change.

## Large capacity (effectively unbounded for this burst)

With one worker, a one-second sender, and queue capacity `10000`, the 30-request
burst returned 30 HTTP 201 responses. Immediately after the burst:

```text
notificationsAccepted=30
notificationsRejected=0
notificationsCompleted=1
notificationsQueued=28
```

One more notification was in flight. Once the worker caught up, `/stats`
reported `accepted=30`, `completed=30`, `queued=0`, and `rejected=0`. This
shows why a large bound can hide overload: the requests finish quickly, but
the background work can take about 30 seconds to clear. It was allowed to
drain before the server was stopped.

At the burst snapshot, 28 messages were waiting and one was in flight: 29
accepted messages were still outstanding. `queued` excludes the in-flight
worker. If 30,000 messages arrived faster than one worker could send them,
capacity 10000 could hold 10,000 waiting messages (plus one in flight) and
reject roughly 20,000; sending 10,000 one-second emails would take about 2
hours 47 minutes to drain.

## Bounded queue and backpressure

The default capacity is `10`. With the same one-second sender and one worker,
the 30-booking burst produced:

```text
Accepted: 30
Rejected: 0
Slowest booking: 94 ms
Total: 1.7 s

Immediately after the burst:
notificationsAccepted=12
notificationsRejected=18
notificationsCompleted=1
notificationsQueued=10
```

The twelfth accepted notification was in flight. After 12 seconds,
`/stats` reported `accepted=12`, `completed=12`, `queued=0`, and
`rejected=18`. All 30 POSTs returned 201: queue backpressure rejects
notification work, not the reservation itself.

## Graceful shutdown

With the same bounded setup, a controlled normal server shutdown started with
`accepted=12`, `completed=1`, `queued=10`, and `rejected=18`. The app printed
`Draining the notification queue...` and exited with
`NotificationCounts(accepted=12, rejected=18, completed=12, queued=0)`.

## What this design still loses

A full queue rejects notification work, not the reservation: some guests can
get a confirmed room without receiving an email. The queue is in memory, so a
process failure can also discard accepted messages; PostgreSQL keeps the
reservations, but the confirmations are not recoverable. The experiment's
December bookings were explicitly cleaned after the measurements. A
transactional outbox is needed for durable delivery.
