from __future__ import annotations

import threading
from datetime import date
from pathlib import Path
from typing import Callable, ContextManager

from flask import Flask, jsonify, request, send_file
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from hotel_booking.api_cache import AvailabilityCache
from hotel_booking.notifications import NotificationCounts
from hotel_booking.reservations import (
    BookingService,
    DateRange,
    Guest,
    Reservation,
    ReservationStore,
)
from hotel_booking.rooms import Room


class Stats:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counts = {
            "searches": 0,
            "databaseQueries": 0,
            "cacheHits": 0,
            "cacheMisses": 0,
        }

    def add(self, counter: str, amount: int = 1) -> None:
        with self._lock:
            self._counts[counter] += amount

    def as_dict(self) -> dict[str, int]:
        with self._lock:
            return self._counts.copy()


class CountingReservationStore:
    def __init__(self, store: ReservationStore, stats: Stats) -> None:
        self._store = store
        self._stats = stats

    def count(self) -> int:
        return self._store.count()

    def has_overlap(self, room: Room, stay: DateRange) -> bool:
        self._stats.add("databaseQueries")
        return self._store.has_overlap(room, stay)

    def next_reservation_id(self) -> str:
        self._stats.add("databaseQueries")
        return self._store.next_reservation_id()

    def save(self, reservation: Reservation) -> None:
        self._store.save(reservation)

    def find(self, reservation_id: str) -> Reservation | None:
        return self._store.find(reservation_id)

    def cancel(self, reservation_id: str) -> bool:
        return self._store.cancel(reservation_id)

    def count_confirmed(self, room: Room, stay: DateRange) -> int:
        return self._store.count_confirmed(room, stay)


def _parse_stay(check_in: object, check_out: object) -> DateRange | None:
    if not isinstance(check_in, str) or not isinstance(check_out, str):
        return None
    try:
        parsed_check_in = date.fromisoformat(check_in)
        parsed_check_out = date.fromisoformat(check_out)
    except ValueError:
        return None
    if parsed_check_in.isoformat() != check_in or parsed_check_out.isoformat() != check_out:
        return None
    stay = DateRange(parsed_check_in, parsed_check_out)
    return stay if stay.is_valid() else None


def create_app(
    rooms: list[Room],
    unit_of_work: Callable[[], ContextManager[BookingService]],
    stats: Stats | None = None,
    cache: AvailabilityCache | None = None,
    notification_counts: Callable[[], NotificationCounts] | None = None,
) -> Flask:
    app = Flask(__name__)
    stats = stats or Stats()
    openapi_file = Path(__file__).resolve().parent.parent / "docs" / "openapi.yaml"

    @app.get("/openapi.yaml")
    def openapi_spec():
        return send_file(openapi_file, mimetype="application/yaml")

    @app.get("/stats")
    def read_stats():
        body = stats.as_dict()
        if notification_counts is not None:
            counts = notification_counts()
            body.update(
                notificationsAccepted=counts.accepted,
                notificationsRejected=counts.rejected,
                notificationsCompleted=counts.completed,
                notificationsQueued=counts.queued,
            )
        return jsonify(body)

    @app.get("/rooms/availability")
    def search_rooms():
        stay = _parse_stay(
            request.args.get("checkIn"),
            request.args.get("checkOut"),
        )
        if stay is None:
            return jsonify(error="Valid check_in and check_out dates are required."), 400

        try:
            limit = int(request.args.get("limit", "20"))
        except ValueError:
            return jsonify(error="limit must be an integer between 1 and 100."), 400
        if not 1 <= limit <= 100:
            return jsonify(error="limit must be an integer between 1 and 100."), 400

        after = request.args.get("after")
        if after is not None and not after.strip():
            return jsonify(error="after must be a non-empty room-number cursor."), 400

        stats.add("searches")
        cache_version = "0"
        search_cache = cache
        if search_cache is not None:
            cached_rooms, cache_version = search_cache.get(stay)
        else:
            cached_rooms = None
        if cached_rooms is None:
            if search_cache is not None:
                stats.add("cacheMisses")
            with unit_of_work() as service:
                available = service.find_free_rooms(stay)
            available.sort(key=lambda room: room.number)
            if search_cache is not None:
                search_cache.set(
                    stay,
                    [{"number": room.number, "type": room.type} for room in available],
                    cache_version,
                )
        else:
            stats.add("cacheHits")
            available = [Room(room["number"], room["type"]) for room in cached_rooms]
        if after is not None:
            available = [room for room in available if room.number > after]
        page = available[:limit]
        next_after = page[-1].number if len(available) > limit else None
        return jsonify(
            rooms=[{"number": room.number, "type": room.type} for room in page],
            limit=limit,
            after=after,
            next_after=next_after,
        )

    @app.post("/reservations")
    def create_reservation():
        try:
            payload = request.get_json()
        except (BadRequest, UnsupportedMediaType):
            return jsonify(error="A valid JSON request body is required."), 400
        if not isinstance(payload, dict):
            return jsonify(error="A JSON object is required."), 400

        guest_data = payload.get("guest")
        room_number = payload.get("room_number")
        if (
            not isinstance(guest_data, dict)
            or not isinstance(guest_data.get("name"), str)
            or not guest_data["name"].strip()
            or not isinstance(guest_data.get("email"), str)
            or not guest_data["email"].strip()
            or not isinstance(room_number, str)
            or not room_number.strip()
        ):
            return jsonify(error="guest.name, guest.email, and room_number are required."), 400
        room_number = room_number.strip()

        stay = _parse_stay(payload.get("check_in"), payload.get("check_out"))
        if stay is None:
            return jsonify(error="Valid check_in and check_out dates are required."), 400

        room = next((room for room in rooms if room.number == room_number), None)
        if room is None:
            return jsonify(error="Room not found."), 404

        guest = Guest(guest_data["name"].strip(), guest_data["email"].strip())
        with unit_of_work() as service:
            result = service.reserve(guest, room, stay)
        if result.outcome == "Unavailable":
            return jsonify(error="Room is unavailable for those dates."), 409
        if result.outcome == "InvalidDates":
            return jsonify(error="check_out must be after check_in."), 400
        if cache is not None:
            cache.invalidate()

        return (
            jsonify(
                reservation_id=result.reservation_id,
                status="Confirmed",
                notification_failed=result.notification_failed,
            ),
            201,
        )

    @app.delete("/reservations/<reservation_id>")
    def cancel_reservation(reservation_id: str):
        with unit_of_work() as service:
            cancelled = service.cancel(reservation_id)
        if not cancelled:
            return jsonify(error="Reservation not found or already cancelled."), 404
        if cache is not None:
            cache.invalidate()
        return "", 204

    return app
