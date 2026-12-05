from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, ContextManager

from flask import Flask, Response, jsonify, make_response, request, send_file
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from hotel_booking.api_cache import AvailabilityCache
from hotel_booking.notifications import NotificationCounts
from hotel_booking.reservations import (
    BookingService,
    DateRange,
    Guest,
    IdempotencyStore,
    Reservation,
    ReservationStore,
)
from hotel_booking.rooms import Room
from hotel_booking.api_reads import READ_FROM_HEADER, ReadAnswer, ReadFrom, ReadYourWrites, answered


@dataclass(frozen=True)
class RequestServices:
    booking: BookingService
    idempotency: IdempotencyStore
    hotel_connection: object | None = None
    payment_connection: object | None = None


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

    def lock_special_request(self, reservation_id: str):
        return self._store.lock_special_request(reservation_id)

    def write_special_request(self, reservation_id: str, text: str, version: dict) -> None:
        self._store.write_special_request(reservation_id, text, version)

    def keep_clash(self, reservation_id: str, rival_id: str, text: str) -> bool:
        return self._store.keep_clash(reservation_id, rival_id, text)

    def confirm_reservation(self, reservation_id: str) -> bool:
        return self._store.confirm_reservation(reservation_id)

    def release_reservation(self, reservation_id: str) -> bool:
        return self._store.release_reservation(reservation_id)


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


def _booking_request_hash(guest: Guest, room: Room, stay: DateRange) -> str:
    values = (
        guest.name,
        guest.email,
        room.number,
        stay.check_in.isoformat(),
        stay.check_out.isoformat(),
    )
    canonical = json.dumps(values, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.md5(canonical, usedforsecurity=False).hexdigest()


def _reservation_response(reservation_id: str, notification_failed: bool) -> Response:
    return jsonify(
        reservation_id=reservation_id,
        status="Confirmed",
        notification_failed=notification_failed,
    )


def _idempotency_key_reused_response() -> Response:
    response = jsonify(
        type="about:blank",
        title="IdempotencyKeyReused",
        status=422,
        detail="This Idempotency-Key was already used for a different request.",
    )
    response.status_code = 422
    response.mimetype = "application/problem+json"
    return response


def _problem_response(status: int, title: str, detail: str) -> Response:
    response = jsonify(
        type="about:blank",
        title=title,
        status=status,
        detail=detail,
    )
    response.status_code = status
    response.mimetype = "application/problem+json"
    return response


def create_app(
    rooms: list[Room],
    unit_of_work: Callable[[], ContextManager[RequestServices]],
    stats: Stats | None = None,
    cache: AvailabilityCache | None = None,
    notification_counts: Callable[[], NotificationCounts] | None = None,
    reads: Callable[[ReadFrom, Callable[[BookingService], object]], ReadAnswer] | None = None,
    own_writes: ReadYourWrites | None = None,
) -> Flask:
    app = Flask(__name__)
    stats = stats or Stats()
    if reads is None:
        def reads(wanted: ReadFrom, work: Callable[[BookingService], object]) -> ReadAnswer:
            with unit_of_work() as services:
                result = work(services.booking)
                response = result if isinstance(result, Response) else make_response(jsonify(result))
                return ReadAnswer(response, wanted)
    if own_writes is None:
        own_writes = ReadYourWrites(
            lambda: datetime.now(timezone.utc),
            timedelta(seconds=0),
        )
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
        read_answer: ReadAnswer | None = None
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
            def find_available(service: BookingService) -> Response:
                found = service.find_free_rooms(stay)
                found.sort(key=lambda room: room.number)
                return jsonify([{"number": room.number, "type": room.type} for room in found])

            read_answer = reads(own_writes.choose(request), find_available)
            available = [
                Room(room["number"], room["type"])
                for room in read_answer.result.get_json()
            ]
            answered(read_answer)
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
        response = jsonify(
            rooms=[{"number": room.number, "type": room.type} for room in page],
            limit=limit,
            after=after,
            next_after=next_after,
        )
        if read_answer is not None:
            response.headers[READ_FROM_HEADER] = read_answer.read_from.value
        return response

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
        key_header = request.headers.get("Idempotency-Key")
        key = key_header.strip() if key_header is not None else None
        if key is not None and not key:
            return jsonify(error="Idempotency-Key must not be empty."), 400

        request_hash = _booking_request_hash(guest, room, stay)
        new_booking = False
        with unit_of_work() as services:
            if key is not None:
                claim = services.idempotency.claim(key, request_hash)
                if not claim.claimed:
                    if claim.stored_hash != request_hash:
                        return _idempotency_key_reused_response()
                    if claim.stored_reservation_id is None:
                        raise RuntimeError("The claimed idempotency key has no reservation.")
                    response = _reservation_response(claim.stored_reservation_id, False)
                else:
                    finalized = False
                    try:
                        result = services.booking.reserve(guest, room, stay)
                        if result.outcome == "Accepted":
                            if result.reservation_id is None:
                                raise RuntimeError("Accepted booking has no reservation ID.")
                            services.idempotency.complete(key, result.reservation_id)
                            finalized = True
                            new_booking = True
                            response = _reservation_response(
                                result.reservation_id,
                                result.notification_failed,
                            )
                        else:
                            finalized = True
                            services.idempotency.release(key)
                            if result.outcome == "Unavailable":
                                return jsonify(error="Room is unavailable for those dates."), 409
                            if result.outcome == "DepositDeclined":
                                return _problem_response(
                                    402,
                                    "DepositDeclined",
                                    "The deposit could not be taken.",
                                )
                            if result.outcome == "PaymentUnavailable":
                                return _problem_response(
                                    503,
                                    "DepositUnconfirmed",
                                    "The deposit result could not be confirmed.",
                                )
                            if result.outcome == "RoomWithdrawn":
                                return _problem_response(
                                    409,
                                    "RoomWithdrawn",
                                    "The room was withdrawn from service.",
                                )
                            return jsonify(error="check_out must be after check_in."), 400
                    finally:
                        if not finalized:
                            services.idempotency.release(key)
            else:
                result = services.booking.reserve(guest, room, stay)
                if result.outcome == "Unavailable":
                    return jsonify(error="Room is unavailable for those dates."), 409
                if result.outcome == "InvalidDates":
                    return jsonify(error="check_out must be after check_in."), 400
                if result.outcome == "DepositDeclined":
                    return _problem_response(
                        402,
                        "DepositDeclined",
                        "The deposit could not be taken.",
                    )
                if result.outcome == "PaymentUnavailable":
                    return _problem_response(
                        503,
                        "DepositUnconfirmed",
                        "The deposit result could not be confirmed.",
                    )
                if result.outcome == "RoomWithdrawn":
                    return _problem_response(
                        409,
                        "RoomWithdrawn",
                        "The room was withdrawn from service.",
                    )
                if result.reservation_id is None:
                    raise RuntimeError("Accepted booking has no reservation ID.")
                new_booking = True
                response = _reservation_response(
                    result.reservation_id,
                    result.notification_failed,
                )

        if new_booking and cache is not None:
            cache.invalidate()

        response.status_code = 201
        if new_booking:
            own_writes.remember(response)
        return response

    @app.get("/reservations/<reservation_id>")
    def read_reservation(reservation_id: str):
        def find(service: BookingService) -> Response:
            found = service.find_reservation(reservation_id)
            if found is None:
                response = jsonify(
                    type="about:blank",
                    title="NotFound",
                    status=404,
                    detail=f"There is no reservation {reservation_id}.",
                )
                response.status_code = 404
                response.mimetype = "application/problem+json"
                return response
            special = service.store.lock_special_request(reservation_id)
            special_request = special[0] if special is not None else None
            version = special[1] if special is not None else {}
            response = jsonify(
                id=found.id,
                room=found.room.number,
                checkIn=found.stay.check_in.isoformat(),
                checkOut=found.stay.check_out.isoformat(),
                status=found.status.value,
                specialRequest=special_request,
                version=version,
            )
            return response

        return answered(reads(own_writes.choose(request), find))

    @app.put("/reservations/<reservation_id>/special-request")
    def edit_special_request(reservation_id: str):
        try:
            payload = request.get_json()
        except (BadRequest, UnsupportedMediaType):
            return _problem_response(400, "InvalidRequest", "Invalid edit.")
        if not isinstance(payload, dict):
            return _problem_response(400, "InvalidRequest", "Invalid edit.")
        text = payload.get("specialRequest")
        based_on = payload.get("basedOn")
        if not isinstance(text, str) or not isinstance(based_on, dict):
            return _problem_response(400, "InvalidRequest", "Invalid edit.")

        with unit_of_work() as services:
            found = services.booking.find_reservation(reservation_id)
            if found is not None and found.status.value == "Pending":
                response = _problem_response(
                    409,
                    "BookingInProgress",
                    "The booking is in progress.",
                )
                response.headers["Retry-After"] = "1"
                return response
            outcome = services.booking.edit_special_request(
                reservation_id,
                text,
                based_on,
            )
        if outcome == "NotFound":
            return _problem_response(404, "NotFound", "Reservation not found.")
        if outcome == "VersionStale":
            return _problem_response(409, "VersionStale", "The edit is stale.")
        if outcome == "EditClash":
            return _problem_response(409, "EditClash", "The edit clashed.")
        if outcome == "InvalidRequest":
            return _problem_response(400, "InvalidRequest", "Invalid special request.")
        with unit_of_work() as services:
            found = services.booking.find_reservation(reservation_id)
            special = services.booking.store.lock_special_request(reservation_id)
        response = jsonify(
            specialRequest=text,
            version=special[1] if special is not None else {},
        )
        response.status_code = 200
        own_writes.remember(response)
        return response

    @app.delete("/reservations/<reservation_id>")
    def cancel_reservation(reservation_id: str):
        with unit_of_work() as services:
            cancelled = services.booking.cancel(reservation_id)
        if not cancelled:
            return jsonify(error="Reservation not found or already cancelled."), 404
        if cache is not None:
            cache.invalidate()
        response = make_response("", 204)
        own_writes.remember(response)
        return response

    return app
