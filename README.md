# Hotel booking

Python/Flask hotel booking API backed by PostgreSQL, with Redis caching for room
availability searches. PostgreSQL is the source of truth for reservations and
rejects overlapping confirmed bookings.
The hotel database is paired with a read replica, and deposits are coordinated
with a separate payments database by PostgreSQL two-phase commit.
Confirmation emails are handed to a bounded in-process queue so a slow sender
does not hold the booking request open. A full queue can reject an email while
the reservation itself still succeeds; inspect these outcomes through `/stats`.

## Run on Windows

Install Python 3 and Docker Desktop, and make sure Docker Desktop is running.
From the project folder, run:

```powershell
.\run.bat
```

On the first run, the script creates `.venv` and installs Python dependencies,
starts PostgreSQL and Redis with Docker Compose, waits until they are ready, and
then starts the API. The API listens at `http://127.0.0.1:5080`. The root path
`/` is not a web page; use the API routes below.

Docker starts the hotel database on `5432`, its read replica on `5433`, the
payments database on `5434`, and Redis on `6379`.

Press `Ctrl+C` to stop the API. To stop the Docker services while preserving
database data, run `.\run.bat stop`.

To run the checks without starting the API:

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\lint-imports.exe
```

## API

- `GET /rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14`
- `POST /reservations`
- `GET /reservations/{reservation_id}`
- `DELETE /reservations/{reservation_id}`
- `GET /stats`
- `GET /openapi.yaml`

`POST /reservations` accepts an optional `Idempotency-Key` header. Reuse the
same key with the same request after a timeout to receive the original booking;
using that key for a different request returns `422`. Keys are stored with
reservations in PostgreSQL and are not automatically expired yet.

The availability search uses Redis cache-aside with a 30-second TTL and a
version key. Booking requests always check PostgreSQL; they never trust cached
availability. Confirmation delivery defaults to one worker and queue capacity
10. To reproduce the P10 measurements in PowerShell:

```powershell
$env:HOTEL_EMAIL_SECONDS = "1"
$env:HOTEL_QUEUE_CAPACITY = "10"
$env:HOTEL_WORKERS = "1"
.\.venv\Scripts\python.exe main.py
```

`Ctrl+C` initiates graceful queue draining. The queue is in memory, so a crash
can lose pending confirmations; see [ADR-004](docs/adr-004-notification-concurrency.md)
and the [queue trace](docs/queue-trace.md).

## Demos

```powershell
.\.venv\Scripts\python.exe main.py --demo
.\.venv\Scripts\python.exe main.py --race
```

`--race` overlaps two in-memory booking attempts. The store lock accepts one and
rejects the other. The web API's cross-process protection is PostgreSQL's
`reservations_no_overlap` exclusion constraint.

`docker compose down` stops the services and preserves the database volume.
`docker compose down -v` also deletes the local development database.
