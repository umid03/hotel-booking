import unittest
import threading
import time
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from typing import Callable

from flask import Flask, Response, jsonify
from flask.testing import FlaskClient

from hotel_booking.api import CountingReservationStore, RequestServices, Stats, create_app
from hotel_booking.api_cache import AvailabilityCache
from hotel_booking.api_reads import (
    READ_FROM_HEADER,
    ReadAnswer,
    ReadFrom,
    ReadYourWrites,
)
from hotel_booking.api_retry import with_backoff
from hotel_booking.notifications import Confirmation, NotificationCounts
from hotel_booking.notifications.internal import (
    EmailNotificationSender,
    QueuedNotificationSender,
)
from hotel_booking.payments.internal import SimulatedPaymentService
from hotel_booking.reservations import BookingService, DateRange, OverlapRejected, Reservation
from hotel_booking.reservations.internal import (
    InMemoryIdempotencyStore,
    InMemoryReservationStore,
)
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
    notification_counts: Callable[[], NotificationCounts] | None = None,
    replica_is_behind: bool = False,
    clock=None,
) -> tuple[Flask, InMemoryReservationStore, Stats]:
    stats = Stats()
    store = store or InMemoryReservationStore()
    replica = InMemoryReservationStore() if replica_is_behind else store
    idempotency = InMemoryIdempotencyStore()

    @contextmanager
    def unit_of_work():
        yield RequestServices(
            booking=BookingService(
                [R7, R8],
                CountingReservationStore(store, stats),
                SimulatedPaymentService(),
                EmailNotificationSender(),
                slow_step_seconds=slow_step_seconds,
            ),
            idempotency=idempotency,
        )

    cache = AvailabilityCache(InMemoryKeyValueStore())
    own_writes = ReadYourWrites(
        clock or (lambda: datetime.now(timezone.utc)),
        timedelta(seconds=5),
    )

    def reads(wanted: ReadFrom, work: Callable[[BookingService], object]) -> ReadAnswer:
        source = store if wanted == ReadFrom.PRIMARY else replica
        service = BookingService(
            [R7, R8],
            CountingReservationStore(source, stats),
            SimulatedPaymentService(),
            EmailNotificationSender(),
            slow_step_seconds=slow_step_seconds,
        )
        result = work(service)
        if not isinstance(result, Response):
            result = Flask(__name__).make_response(jsonify(result))
        return ReadAnswer(result, wanted)

    if notification_counts is None:
        app = create_app([R7, R8], unit_of_work, stats, cache, None, reads, own_writes)
    else:
        app = create_app(
            [R7, R8],
            unit_of_work,
            stats,
            cache,
            notification_counts,
            reads,
            own_writes,
        )
    return app, store, stats


def new_client() -> tuple[FlaskClient, Stats]:
    app, _, stats = new_app()
    return app.test_client(), stats


class TestClock:
    def __init__(self) -> None:
        self.now = datetime(2026, 11, 12, 9, 0, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        return self.now


def read(client: FlaskClient, path: str, after=None):
    cookie = after.headers.get("Set-Cookie") if after is not None else None
    headers = {"Cookie": cookie.split(";")[0]} if cookie else {}
    return client.get(path, headers=headers)


def answered_by(response: Response) -> str:
    return response.headers[READ_FROM_HEADER]


class ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client, self.stats = new_client()

    def test_late_checkout_edit_returns_200_and_version(self) -> None:
        booked = self.client.post(
            "/reservations",
            json={
                "guest": {"name": "Maya", "email": "maya@example.com"},
                "room_number": "R7",
                "check_in": "2026-11-12",
                "check_out": "2026-11-14",
            },
        )
        rid = booked.json["reservation_id"]
        response = self.client.put(
            f"/reservations/{rid}/special-request",
            json={"specialRequest": "late checkout", "basedOn": {}},
        )
        self.assertEqual(200, response.status_code)
        self.assertEqual({"A": 1}, response.json["version"])

    def test_second_edit_is_version_stale(self) -> None:
        booked = self.client.post(
            "/reservations",
            json={
                "guest": {"name": "Maya", "email": "maya@example.com"},
                "room_number": "R7",
                "check_in": "2026-11-12",
                "check_out": "2026-11-14",
            },
        )
        rid = booked.json["reservation_id"]
        self.client.put(
            f"/reservations/{rid}/special-request",
            json={"specialRequest": "late checkout", "basedOn": {}},
        )
        response = self.client.put(
            f"/reservations/{rid}/special-request",
            json={"specialRequest": "early check-in", "basedOn": {}},
        )
        self.assertEqual(409, response.status_code)
        self.assertEqual("VersionStale", response.json["title"])

    def test_concurrent_extra_bed_edit_records_clash(self) -> None:
        booked = self.client.post(
            "/reservations",
            json={
                "guest": {"name": "Maya", "email": "maya@example.com"},
                "room_number": "R7",
                "check_in": "2026-11-12",
                "check_out": "2026-11-14",
            },
        )
        rid = booked.json["reservation_id"]
        self.client.put(
            f"/reservations/{rid}/special-request",
            json={"specialRequest": "late checkout", "basedOn": {}},
        )
        response = self.client.put(
            f"/reservations/{rid}/special-request",
            json={"specialRequest": "extra bed", "basedOn": {"B": 1}},
        )
        self.assertEqual(409, response.status_code)
        self.assertEqual("EditClash", response.json["title"])

    def test_booking_in_progress_returns_retry_after(self) -> None:
        app, store, _ = new_app()
        client = app.test_client()
        booked = client.post(
            "/reservations",
            json={
                "guest": {"name": "Nora", "email": "nora@example.com"},
                "room_number": "R8",
                "check_in": "2026-11-20",
                "check_out": "2026-11-22",
            },
        )
        rid = booked.json["reservation_id"]
        for row in store._rows:
            if row.id == rid:
                from hotel_booking.reservations import ReservationStatus
                row.status = ReservationStatus.PENDING
        response = client.put(
            f"/reservations/{rid}/special-request",
            json={"specialRequest": "late checkout", "basedOn": {}},
        )
        self.assertEqual(409, response.status_code)
        self.assertEqual("1", response.headers.get("Retry-After"))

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
        self.assertIn("version: 1.6.0", spec)
        self.assertIn("name: Idempotency-Key", spec)
        self.assertIn('"422":', spec)
        for field in (
            "notificationsAccepted",
            "notificationsRejected",
            "notificationsCompleted",
            "notificationsQueued",
        ):
            self.assertIn(field, spec)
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

    def test_a_booking_can_be_read_back(self) -> None:
        app, _, _ = new_app()
        client = app.test_client(use_cookies=False)
        posted = client.post(
            "/reservations",
            json={
                "guest": {"name": "Maya", "email": "maya@example.com"},
                "room_number": "R7",
                "check_in": "2026-11-12",
                "check_out": "2026-11-14",
            },
        )

        page = client.get("/reservations/R101")
        missing = client.get("/reservations/R999")

        self.assertEqual(201, posted.status_code)
        self.assertEqual(200, page.status_code)
        self.assertEqual(404, missing.status_code)

    def test_a_guest_sees_her_own_booking_while_the_replica_is_behind(self) -> None:
        app, _, _ = new_app(replica_is_behind=True)
        client = app.test_client(use_cookies=False)
        booked = client.post(
            "/reservations",
            json={
                "guest": {"name": "Maya", "email": "maya@example.com"},
                "room_number": "R7",
                "check_in": "2026-11-12",
                "check_out": "2026-11-14",
            },
        )

        page = read(client, "/reservations/R101", after=booked)

        self.assertEqual(200, page.status_code)
        self.assertEqual("primary", answered_by(page))

    def test_someone_who_has_not_written_reads_the_replica(self) -> None:
        app, _, _ = new_app(replica_is_behind=True)
        client = app.test_client(use_cookies=False)
        client.post(
            "/reservations",
            json={
                "guest": {"name": "Maya", "email": "maya@example.com"},
                "room_number": "R7",
                "check_in": "2026-11-12",
                "check_out": "2026-11-14",
            },
        )

        page = read(client, "/reservations/R101")

        self.assertEqual(404, page.status_code)
        self.assertEqual("replica", answered_by(page))

    def test_her_reads_go_back_to_the_replica_when_the_window_ends(self) -> None:
        clock = TestClock()
        app, _, _ = new_app(replica_is_behind=True, clock=clock)
        client = app.test_client(use_cookies=False)
        booked = client.post(
            "/reservations",
            json={
                "guest": {"name": "Maya", "email": "maya@example.com"},
                "room_number": "R7",
                "check_in": "2026-11-12",
                "check_out": "2026-11-14",
            },
        )

        clock.now += timedelta(seconds=4.9)
        page = read(client, "/reservations/R101", after=booked)
        self.assertEqual("primary", answered_by(page))

        clock.now += timedelta(seconds=0.2)
        page = read(client, "/reservations/R101", after=booked)
        self.assertEqual("replica", answered_by(page))

    def test_stats_count_searches_and_store_queries(self) -> None:
        app, _, _ = new_app(
            notification_counts=lambda: NotificationCounts(0, 0, 0, 0)
        )
        client = app.test_client()
        client.get(
            "/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14"
        )

        response = client.get("/stats")

        self.assertEqual(
            {
                "searches": 1,
                "databaseQueries": 2,
                "cacheHits": 0,
                "cacheMisses": 1,
                "notificationsAccepted": 0,
                "notificationsRejected": 0,
                "notificationsCompleted": 0,
                "notificationsQueued": 0,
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


MAYA_R7 = {
    "guest": {"name": "Maya", "email": "maya@example.com"},
    "room_number": "R7",
    "check_in": "2026-11-12",
    "check_out": "2026-11-14",
}


class SafeRetryTests(unittest.TestCase):
    def test_the_same_key_twice_makes_one_booking_and_returns_the_same_id(self) -> None:
        app, store, _ = new_app()
        client = app.test_client()

        first = client.post(
            "/reservations",
            json=MAYA_R7,
            headers={"Idempotency-Key": "k-7f3a"},
        )
        retry = client.post(
            "/reservations",
            json=MAYA_R7,
            headers={"Idempotency-Key": "k-7f3a"},
        )

        self.assertEqual(201, first.status_code)
        self.assertEqual(201, retry.status_code)
        self.assertEqual(first.data, retry.data)
        self.assertEqual(1, store.count(), "the retry did not book again")

    def test_same_key_with_a_different_request_returns_422(self) -> None:
        app, store, _ = new_app()
        client = app.test_client()

        first = client.post(
            "/reservations",
            json=MAYA_R7,
            headers={"Idempotency-Key": "k-7f3a"},
        )
        different_request = {**MAYA_R7, "room_number": "R8"}
        retry = client.post(
            "/reservations",
            json=different_request,
            headers={"Idempotency-Key": "k-7f3a"},
        )

        self.assertEqual(201, first.status_code)
        self.assertEqual(422, retry.status_code)
        self.assertEqual("IdempotencyKeyReused", retry.json["title"])
        self.assertEqual("application/problem+json", retry.mimetype)
        self.assertEqual(1, store.count())

    def test_different_keys_make_distinct_bookings(self) -> None:
        app, store, _ = new_app()
        client = app.test_client()

        first = client.post(
            "/reservations",
            json=MAYA_R7,
            headers={"Idempotency-Key": "k-one"},
        )
        second = client.post(
            "/reservations",
            json={**MAYA_R7, "room_number": "R8"},
            headers={"Idempotency-Key": "k-two"},
        )

        self.assertEqual(201, first.status_code)
        self.assertEqual(201, second.status_code)
        self.assertEqual(2, store.count())

    def test_concurrent_retries_with_the_same_key_make_one_booking(self) -> None:
        app, store, _ = new_app(slow_step_seconds=0.05)
        barrier = threading.Barrier(2)
        responses: list[tuple[int, bytes]] = []

        def book() -> None:
            with app.test_client() as client:
                barrier.wait()
                response = client.post(
                    "/reservations",
                    json=MAYA_R7,
                    headers={"Idempotency-Key": "k-concurrent"},
                )
                responses.append((response.status_code, response.data))

        first = threading.Thread(target=book)
        second = threading.Thread(target=book)
        first.start()
        second.start()
        first.join()
        second.join()

        self.assertEqual([201, 201], sorted(status for status, _ in responses))
        self.assertEqual(responses[0][1], responses[1][1])
        self.assertEqual(1, store.count())

    def test_a_rejected_booking_releases_its_key_for_a_later_attempt(self) -> None:
        app, store, _ = new_app()
        client = app.test_client()
        existing = client.post("/reservations", json=MAYA_R7)

        rejected = client.post(
            "/reservations",
            json=MAYA_R7,
            headers={"Idempotency-Key": "k-retry-after-release"},
        )
        client.delete(f"/reservations/{existing.json['reservation_id']}")
        accepted = client.post(
            "/reservations",
            json=MAYA_R7,
            headers={"Idempotency-Key": "k-retry-after-release"},
        )

        self.assertEqual(201, existing.status_code)
        self.assertEqual(409, rejected.status_code)
        self.assertEqual(201, accepted.status_code)
        self.assertEqual(2, store.count())

    def test_retry_helper_respects_deadline_and_does_not_retry_permanent_errors(self) -> None:
        attempts = 0
        slept = 0
        clock = 0
        attempt_ms = 0

        def operation() -> str:
            nonlocal attempts, clock
            attempts += 1
            clock += attempt_ms
            raise TimeoutError("the server never answered")

        def sleep(milliseconds: int) -> None:
            nonlocal slept, clock
            slept += milliseconds
            clock += milliseconds

        with self.assertRaises(TimeoutError) as failure:
            with_backoff(
                operation,
                deadline_ms=1000,
                wait=lambda ceiling: ceiling,
                sleep=sleep,
                now=lambda: clock,
            )

        self.assertEqual("the server never answered", str(failure.exception))
        self.assertEqual(4, attempts)
        self.assertEqual(700, slept)

        attempts, slept, clock, attempt_ms = 0, 0, 0, 300
        with self.assertRaises(TimeoutError):
            with_backoff(
                operation,
                deadline_ms=1000,
                wait=lambda ceiling: ceiling,
                sleep=sleep,
                now=lambda: clock,
            )
        self.assertEqual(3, attempts)
        self.assertEqual(300, slept)

        def permanent_error() -> None:
            raise ValueError("do not retry a bad request")

        with self.assertRaisesRegex(ValueError, "do not retry"):
            with_backoff(permanent_error, deadline_ms=1000, now=lambda: clock)

        attempts, clock = 0, 0

        def oversleep(milliseconds: int) -> None:
            nonlocal clock
            clock += 1000

        with self.assertRaises(TimeoutError):
            with_backoff(
                operation,
                deadline_ms=1000,
                wait=lambda ceiling: 100,
                sleep=oversleep,
                now=lambda: clock,
            )
        self.assertEqual(1, attempts, "do not start another attempt after an overslept deadline")


class QueueTests(unittest.TestCase):
    def _confirmation(self, number: int) -> Confirmation:
        return Confirmation(
            f"R{number}",
            f"guest{number}@example.com",
            "R7",
            date(2026, 12, 1),
            date(2026, 12, 2),
        )

    def test_booking_does_not_wait_for_a_slow_confirmation(self) -> None:
        slow = EmailNotificationSender(send_seconds=1)
        notifications = QueuedNotificationSender(slow, capacity=10, workers=1)
        self.addCleanup(notifications.close, False)

        started = time.monotonic()
        notifications.send_confirmation(self._confirmation(1))
        handed_over = time.monotonic() - started

        self.assertLess(handed_over, 0.1)
        self.assertEqual(0, slow.sent)
        self.assertEqual(1, notifications.counts().accepted)

    def test_burst_larger_than_bound_is_refused_and_counted(self) -> None:
        notifications = QueuedNotificationSender(
            EmailNotificationSender(send_seconds=1),
            capacity=10,
            workers=1,
        )
        self.addCleanup(notifications.close, False)

        for number in range(30):
            notifications.send_confirmation(self._confirmation(number))

        counts = notifications.counts()
        in_flight = counts.accepted - counts.completed - counts.queued
        self.assertEqual(30, counts.accepted + counts.rejected)
        self.assertLessEqual(counts.queued, 10)
        self.assertGreater(counts.rejected, 0)
        self.assertGreaterEqual(in_flight, 0)
        self.assertLessEqual(in_flight, 1)

    def test_drained_shutdown_finishes_every_accepted_confirmation(self) -> None:
        slow = EmailNotificationSender(send_seconds=0.02)
        notifications = QueuedNotificationSender(slow, capacity=10, workers=1)
        self.addCleanup(notifications.close, False)
        for number in range(10):
            notifications.send_confirmation(self._confirmation(number))

        notifications.close(drain=True)

        counts = notifications.counts()
        self.assertEqual(10, counts.accepted)
        self.assertEqual(10, counts.completed)
        self.assertEqual(0, counts.queued)
        self.assertEqual(10, slow.sent)


if __name__ == "__main__":
    unittest.main()
