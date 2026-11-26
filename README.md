# Hotel booking

Python/Flask hotel booking API backed by PostgreSQL, with Redis caching for room
availability searches. PostgreSQL is the source of truth for reservations and
rejects overlapping confirmed bookings.

## Run on Windows

From the project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
docker compose up -d
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe main.py
```

The API listens at `http://127.0.0.1:5080`. The root path `/` is not a web page;
use the API routes below.

To run the checks without starting the API:

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\lint-imports.exe
```

## API

- `GET /rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14`
- `POST /reservations`
- `DELETE /reservations/{reservation_id}`
- `GET /stats`
- `GET /openapi.yaml`

The availability search uses Redis cache-aside with a 30-second TTL and a
version key. Booking requests always check PostgreSQL; they never trust cached
availability.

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
