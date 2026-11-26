import unittest
import threading
import time
from contextlib import contextmanager
from datetime import date

from flask import Flask
from flask.testing import FlaskClient

from hotel_booking.api import CountingReservationStore, Stats, create_app
from hotel_booking.api_cache import AvailabilityCache
from hotel_booking.notifications.internal import EmailNotificationSender
from hotel_booking.reservations import BookingService, DateRange, OverlapRejected, Reservation
from hotel_booking.reservations.internal import InMemoryReservationStore
from hotel_booking.rooms import Room

R7 = Room("R7", "Standard")
R8 = Room("R8", "Deluxe")
BOTH_FREE = [{"number": "R7", "type": "Standard"}, {"number": "R8", "type": "Deluxe"}]
ONLY_R8 = [{"number": "R8", "type": "Deluxe"}]


class InMemoryKeyValueStore:
    def __init__(self) -> None:
        self._values: dict[str, tuple[str, float | None]] = {}

    def get(self, key: str) -> str | None:
        entry = self._values.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if expires_at is not None and expires_at <= time.monotonic():
            del self._values[key]
            return None
        return value

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        self._values[key] = (value, time.monotonic() + ttl_seconds)

    def increment(self, key: str) -> int:
        value = int(self.get(key) or "0") + 1
        self._values[key] = (str(value), None)
        return value


def new_app(
    store: InMemoryReservationStore | None = None,
    slow_step_seconds: float = 0,
) -> tuple[Flask, InMemoryReservationStore, Stats]:
    stats = Stats()
    store = store or InMemoryReservationStore()

    @contextmanager
    def unit_of_work():
        yield BookingService(
            [R7, R8],
            CountingReservationStore(store, stats),
            EmailNotificationSender(),
            slow_step_seconds=slow_step_seconds,
        )

    cache = AvailabilityCache(InMemoryKeyValueStore())
    return create_app([R7, R8], unit_of_work, stats, cache), store, stats


def new_client() -> tuple[FlaskClient, Stats]:
    app, _, stats = new_app()
    return app.test_client(), stats


class ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client, self.stats = new_client()

    def test_room_search_returns_200(self) -> None:
        first_page = self.client.get(
            "/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14&limit=1"
        )
        second_page = self.client.get(
            "/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14&limit=1&after=R7"
        )
        legacy_route = self.client.get("/rooms")
        openapi = self.client.get("/openapi.yaml")
        spec = openapi.get_data(as_text=True)

        self.assertEqual(200, first_page.status_code)
        self.assertEqual(
            [{"number": "R7", "type": "Standard"}],
            first_page.json["rooms"],
        )
        self.assertEqual("R7", first_page.json["next_after"])
        self.assertEqual(200, second_page.status_code)
        self.assertEqual([{"number": "R8", "type": "Deluxe"}], second_page.json["rooms"])
        self.assertIsNone(second_page.json["next_after"])
        self.assertEqual(404, legacy_route.status_code)
        self.assertEqual(200, openapi.status_code)
        self.assertIn("  /rooms/availability:", spec)
        self.assertNotIn("  /rooms:", spec)
        openapi.close()

    def test_booking_returns_201_then_409_for_overlap(self) -> None:
        first = self.client.post(
            "/reservations",
            json={
                "guest": {"name": "Maya", "email": "maya@example.com"},
                "room_number": "R7",
                "check_in": "2026-11-12",
                "check_out": "2026-11-14",
            },
        )
        second = self.client.post(
            "/reservations",
            json={
                "guest": {"name": "Omar", "email": "omar@example.com"},
                "room_number": "R7",
                "check_in": "2026-11-13",
                "check_out": "2026-11-15",
            },
        )

        self.assertEqual(201, first.status_code)
        self.assertEqual("R101", first.json["reservation_id"])
        self.assertEqual(409, second.status_code)

    def test_invalid_dates_return_400(self) -> None:
        response = self.client.post(
            "/reservations",
            json={
                "guest": {"name": "Maya", "email": "maya@example.com"},
                "room_number": "R7",
                "check_in": "2026-11-14",
                "check_out": "2026-11-14",
            },
        )
        non_iso_date = self.client.get(
            "/rooms/availability?checkIn=20261112&checkOut=20261114"
        )

        self.assertEqual(400, response.status_code)
        self.assertEqual(400, non_iso_date.status_code)

    def test_cancel_returns_204_then_404(self) -> None:
        created = self.client.post(
            "/reservations",
            json={
                "guest": {"name": "Maya", "email": "maya@example.com"},
                "room_number": "R7",
                "check_in": "2026-11-12",
                "check_out": "2026-11-14",
            },
        )
        reservation_id = created.json["reservation_id"]

        cancelled = self.client.delete(f"/reservations/{reservation_id}")
        missing = self.client.delete(f"/reservations/{reservation_id}")

        self.assertEqual(204, cancelled.status_code)
        self.assertEqual(404, missing.status_code)

    def test_stats_count_searches_and_store_queries(self) -> None:
        self.client.get(
            "/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14"
        )

        response = self.client.get("/stats")

        self.assertEqual(
            {
                "searches": 1,
                "databaseQueries": 2,
                "cacheHits": 0,
                "cacheMisses": 1,
            },
            response.json,
        )

    def test_successful_booking_invalidates_cached_availability(self) -> None:
        first = self.client.get(
            "/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14"
        )
        created = self.client.post(
            "/reservations",
            json={
                "guest": {"name": "Maya", "email": "maya@example.com"},
                "room_number": "R7",
                "check_in": "2026-11-12",
                "check_out": "2026-11-14",
            },
        )
        after_booking = self.client.get(
            "/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14"
        )

        self.assertEqual(BOTH_FREE, first.json["rooms"])
        self.assertEqual(201, created.status_code)
        self.assertEqual(ONLY_R8, after_booking.json["rooms"])

    def test_successful_cancellation_invalidates_cached_availability(self) -> None:
        created = self.client.post(
            "/reservations",
            json={
                "guest": {"name": "Maya", "email": "maya@example.com"},
                "room_number": "R7",
                "check_in": "2026-11-12",
                "check_out": "2026-11-14",
            },
        )
        self.client.get(
            "/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14"
        )
        cancelled = self.client.delete(
            f"/reservations/{created.json['reservation_id']}"
        )
        after_cancellation = self.client.get(
            "/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14"
        )

        self.assertEqual(204, cancelled.status_code)
        self.assertEqual(BOTH_FREE, after_cancellation.json["rooms"])

    def test_overlapping_save_rejection_returns_409(self) -> None:
        class ConflictingStore(InMemoryReservationStore):
            def save(self, reservation: Reservation) -> None:
                raise OverlapRejected(f"Simulated conflict for {reservation.id}")

        app, _, _ = new_app(store=ConflictingStore())
        response = app.test_client().post(
            "/reservations",
            json={
                "guest": {"name": "Maya", "email": "maya@example.com"},
                "room_number": "R7",
                "check_in": "2026-11-12",
                "check_out": "2026-11-14",
            },
        )

        self.assertEqual(409, response.status_code)

    def test_concurrent_overlapping_bookings_accept_only_one(self) -> None:
        app, store, _ = new_app(slow_step_seconds=0.1)
        barrier = threading.Barrier(2)
        statuses: list[int] = []
        stay = DateRange(date(2026, 11, 12), date(2026, 11, 14))

        def book(name: str, email: str) -> None:
            with app.test_client() as client:
                barrier.wait()
                response = client.post(
                    "/reservations",
                    json={
                        "guest": {"name": name, "email": email},
                        "room_number": "R7",
                        "check_in": "2026-11-12",
                        "check_out": "2026-11-14",
                    },
                )
                statuses.append(response.status_code)

        maya = threading.Thread(target=book, args=("Maya", "maya@example.com"))
        omar = threading.Thread(target=book, args=("Omar", "omar@example.com"))
        maya.start()
        omar.start()
        maya.join()
        omar.join()

        self.assertCountEqual([201, 409], statuses)
        self.assertEqual(1, store.count_confirmed(R7, stay))


if __name__ == "__main__":
    unittest.main()
