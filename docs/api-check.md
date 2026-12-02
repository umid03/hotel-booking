# P07 API check

From the project folder, install dependencies into the project virtual
environment with `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`.
Start PostgreSQL with `docker compose up -d`, wait until the `db` service is
healthy, then start the app with `.\.venv\Scripts\python.exe main.py`. Using
plain `python` may select a different interpreter without the dependencies.
The Compose credentials are for this local development database only. These
seven requests use the app at `http://localhost:5080`.

1. Search for rooms:

   ```powershell
   curl.exe -i "http://localhost:5080/rooms/availability?checkIn=2027-01-12&checkOut=2027-01-14&limit=10"
   ```

   Expected: `200`; the response lists available rooms.

2. Create Maya's R7 reservation:

   ```powershell
   curl.exe -i -H "Content-Type: application/json" --data-binary "@docs/requests/maya-r7.json" "http://localhost:5080/reservations"
   ```

   Expected: `201`; record the returned `reservation_id`.

3. Try to book the overlapping dates for Omar:

   ```powershell
   curl.exe -i -H "Content-Type: application/json" --data-binary "@docs/requests/omar-r7.json" "http://localhost:5080/reservations"
   ```

   Expected: `409`.

4. Book R8 for Omar:

   ```powershell
   curl.exe -i -H "Content-Type: application/json" --data-binary "@docs/requests/omar-r8.json" "http://localhost:5080/reservations"
   ```

   Expected: `201`.

5. Search with an invalid date range:

   ```powershell
   curl.exe -i "http://localhost:5080/rooms/availability?checkIn=2027-01-14&checkOut=2027-01-14"
   ```

   Expected: `400`.

6. Cancel Maya's reservation, substituting the ID from step 2:

   ```powershell
   curl.exe -i -X DELETE "http://localhost:5080/reservations/RESERVATION_ID"
   ```

   Expected: `204`.

7. Cancel the same reservation again:

   ```powershell
   curl.exe -i -X DELETE "http://localhost:5080/reservations/RESERVATION_ID"
   ```

   Expected: `404`.

To check persistence, do this after step 2 and before step 6 cancels Maya's
reservation: stop only the app process, run
`.\.venv\Scripts\python.exe main.py` again, then repeat the search from step 1.
The response should still omit R7. PostgreSQL's named volume is not removed by
an app restart.

## P11 idempotency check

`db/init.sql` creates `idempotency_keys` for a new database. If the named volume
already existed before P11, apply the additive table migration without deleting
the volume or its reservations:

```powershell
docker compose exec -T db psql -U hotel_booking -d hotel_booking -v ON_ERROR_STOP=1 -c "CREATE TABLE IF NOT EXISTS idempotency_keys (key TEXT PRIMARY KEY, request_hash TEXT NOT NULL, reservation_id TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now());"
```

In PowerShell, use a unique key and a date range not used by other tests:

```powershell
$key = "p11-check-$([guid]::NewGuid().ToString('N'))"
$body = '{"guest":{"name":"P11 Maya","email":"p11-maya@example.com"},"room_number":"R7","check_in":"2099-12-01","check_out":"2099-12-03"}'
$differentBody = '{"guest":{"name":"P11 Maya","email":"p11-maya@example.com"},"room_number":"R8","check_in":"2099-12-01","check_out":"2099-12-03"}'
curl.exe -s -i -X POST "http://localhost:5080/reservations" -H "Content-Type: application/json" -H "Idempotency-Key: $key" --data-raw $body
curl.exe -s -i -X POST "http://localhost:5080/reservations" -H "Content-Type: application/json" -H "Idempotency-Key: $key" --data-raw $body
curl.exe -s -i -X POST "http://localhost:5080/reservations" -H "Content-Type: application/json" -H "Idempotency-Key: $key" --data-raw $differentBody
curl.exe -s -i -X POST "http://localhost:5080/reservations" -H "Content-Type: application/json" --data-raw $body
docker compose exec -T db psql -U hotel_booking -d hotel_booking -c "SELECT key, reservation_id FROM idempotency_keys WHERE key = '$key';"
```

Expected: the first two requests return the same 201 body and reservation ID;
the third returns 422 `IdempotencyKeyReused`; the fourth, without a key,
preserves the P10 behavior and returns 409. The query returns one key row.
After recording the result, remove only this test's rows:

```powershell
docker compose exec -T db psql -U hotel_booking -d hotel_booking -v ON_ERROR_STOP=1 -c "DELETE FROM reservations WHERE id = (SELECT reservation_id FROM idempotency_keys WHERE key = '$key'); DELETE FROM idempotency_keys WHERE key = '$key';"
```
