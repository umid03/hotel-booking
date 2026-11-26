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
