from __future__ import annotations

import json
import math
import sys
import time
from datetime import date
from urllib.request import urlopen

BASE_URL = "http://127.0.0.1:5080"
SEARCHES = 1_000


def get_json(url: str) -> dict[str, object]:
    with urlopen(url, timeout=10) as response:
        return json.load(response)


def main() -> None:
    if len(sys.argv) == 1:
        check_in = date(2026, 11, 12)
        check_out = date(2026, 11, 14)
    elif len(sys.argv) == 3:
        check_in = date.fromisoformat(sys.argv[1])
        check_out = date.fromisoformat(sys.argv[2])
    else:
        raise SystemExit("Usage: python tools/measure.py [CHECK_IN CHECK_OUT]")

    if check_out <= check_in:
        raise SystemExit("CHECK_OUT must be after CHECK_IN.")

    search_url = (
        f"{BASE_URL}/rooms/availability?"
        f"checkIn={check_in.isoformat()}&checkOut={check_out.isoformat()}"
    )
    before = get_json(f"{BASE_URL}/stats")
    durations_ms: list[float] = []
    for _ in range(SEARCHES):
        started = time.perf_counter()
        get_json(search_url)
        durations_ms.append((time.perf_counter() - started) * 1_000)
    after = get_json(f"{BASE_URL}/stats")

    average_ms = sum(durations_ms) / len(durations_ms)
    p95_ms = sorted(durations_ms)[math.ceil(0.95 * len(durations_ms)) - 1]
    print(f"Average: {average_ms:.3f} ms")
    print(f"p95: {p95_ms:.3f} ms")
    print(f"Total: {sum(durations_ms):.3f} ms")

    counters = ("searches", "databaseQueries", "cacheHits", "cacheMisses")
    difference = {
        counter: int(after[counter]) - int(before[counter])
        for counter in counters
    }
    print(f"GET /stats difference: {json.dumps(difference, separators=(',', ':'))}")


if __name__ == "__main__":
    main()
