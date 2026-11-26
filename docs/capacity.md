# P07 capacity estimate

## Known course input

The P07 S1 load is 200 guests searching within one minute.

- Average search rate: 200 requests / 60 seconds = 3.33 searches/second.
- This is a one-minute average, not a guarantee about the instantaneous burst.

## Planning assumptions (not course facts)

- 100 new reservations per day.
- Each stored reservation, including its share of indexes, uses about 2 KiB.
- Reservation data is retained for 5 years.
- A search request averages 1 KiB and its response averages 4 KiB.

These values are placeholders until measured or replaced with L04 notes.

## Estimated storage

100 reservations/day × 365 days/year × 5 years × 2 KiB/reservation
= 365,000 KiB, or about 357 MiB.

This estimate excludes backups, write-ahead logs, and database overhead beyond
the assumed 2 KiB per reservation.

## Estimated search bandwidth

At 200 searches per minute:

- Inbound: 200 × 1 KiB / 60 seconds = about 3.33 KiB/second.
- Outbound: 200 × 4 KiB / 60 seconds = about 13.33 KiB/second.
- Combined payload: about 16.67 KiB/second, or about 0.14 Mbit/second.

The request and response sizes are assumptions. This estimate excludes HTTP
headers, TLS overhead, database traffic, retries, and bursts.

## Measure after deployment

- P08 local sequential run: 1,000 searches took 2,000 availability checks with no
  cache, and 2 checks with Redis cache-aside (999 hits, 1 miss).
- Measured p95 was 107.596 ms without cache and 32.016 ms with cache, for two
  rooms and one user. This is not a load test at the P07 rate of 200 searches/minute.
- The experiment counted database checks; it did not measure energy. S6's
  20% energy target remains unverified.

- Search requests per second and the largest short-duration burst.
- p50, p95, and p99 search latency, plus error rate.
- Actual request and response sizes.
- Reservations written per day and actual table/index size.
- PostgreSQL connection count, query latency, and storage growth.
