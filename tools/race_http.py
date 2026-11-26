from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


PAYLOADS = (
    {
        "guest": {"name": "Maya", "email": "maya@example.com"},
        "room_number": "R7",
        "check_in": "2026-11-12",
        "check_out": "2026-11-14",
    },
    {
        "guest": {"name": "Omar", "email": "omar@example.com"},
        "room_number": "R7",
        "check_in": "2026-11-12",
        "check_out": "2026-11-14",
    },
)


def send_booking(url: str, payload: dict[str, object], barrier: Barrier) -> dict[str, object]:
    request = Request(
        f"{url.rstrip('/')}/reservations",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    barrier.wait()
    try:
        with urlopen(request, timeout=15) as response:
            body = response.read().decode("utf-8")
            return {"url": url, "status": response.status, "body": body}
    except HTTPError as error:
        return {
            "url": url,
            "status": error.code,
            "body": error.read().decode("utf-8"),
        }
    except URLError as error:
        raise RuntimeError(f"Could not reach {url}: {error.reason}") from error


def main() -> None:
    parser = argparse.ArgumentParser(description="Send two overlapping bookings concurrently.")
    parser.add_argument("--url", default="http://127.0.0.1:5080")
    parser.add_argument("--second-url")
    args = parser.parse_args()
    urls = (args.url, args.second_url or args.url)
    barrier = Barrier(2)
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(send_booking, url, payload, barrier)
            for url, payload in zip(urls, PAYLOADS)
        ]
        results = [future.result() for future in futures]
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
