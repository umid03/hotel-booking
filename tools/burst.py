"""Send thirty non-overlapping December bookings and show request/queue counters."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:5080"
BURST = 30


def book(night: int, room: str) -> tuple[int, float, str]:
    guest = f"Guest{night}{room}"
    body = {
        "guest": {"name": guest, "email": f"{guest.lower()}@example.com"},
        "room_number": room,
        "check_in": f"2026-12-{night:02d}",
        "check_out": f"2026-12-{night + 1:02d}",
    }
    request = urllib.request.Request(
        f"{BASE}/reservations",
        method="POST",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            body = response.read().decode("utf-8")
            return response.status, time.monotonic() - started, body
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8")
        return error.code, time.monotonic() - started, body


def main() -> None:
    print(f"Sending {BURST} bookings, one after another...\n")
    accepted = 0
    rejected = 0
    failures: list[str] = []
    slowest = 0.0
    started = time.monotonic()
    for index in range(BURST):
        night = 1 + index // 2
        room = "R7" if index % 2 == 0 else "R8"
        status, seconds, body = book(night, room)
        slowest = max(slowest, seconds)
        if status == 201:
            accepted += 1
        else:
            rejected += 1
            failures.append(f"{status}: {body}")
    total = time.monotonic() - started

    print(f"Accepted: {accepted}")
    print(f"Rejected: {rejected}")
    for failure in failures:
        print(f"Booking error: {failure}")
    if slowest < 1:
        print(f"Slowest booking: {slowest * 1000:.0f} ms")
    else:
        print(f"Slowest booking: {slowest:.2f} s")
    print(f"Total: {total:.1f} s\n")
    with urllib.request.urlopen(f"{BASE}/stats", timeout=15) as response:
        print("GET /stats")
        print(response.read().decode("utf-8"))


if __name__ == "__main__":
    main()
