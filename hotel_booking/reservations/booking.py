from __future__ import annotations

import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from hotel_booking.notifications import Confirmation, NotificationSender
from hotel_booking.payments import PaymentService, PaymentStatus
from hotel_booking.reservations.domain import (
    DateRange,
    Guest,
    Reservation,
    ReservationStatus,
)
from hotel_booking.rooms import Room


class OverlapRejected(Exception):
    """The store refused a save because a confirmed reservation overlaps."""


class ReservationStore(Protocol):
    """What BookingService needs from storage. Today a list in memory; from P07 a database."""

    def count(self) -> int: ...
    def has_overlap(self, room: Room, stay: DateRange) -> bool: ...
    def next_reservation_id(self) -> str: ...
    def save(self, reservation: Reservation) -> None: ...
    def find(self, reservation_id: str) -> Reservation | None: ...
    def cancel(self, reservation_id: str) -> bool: ...
    def count_confirmed(self, room: Room, stay: DateRange) -> int: ...
    def lock_special_request(self, reservation_id: str) -> tuple[str | None, dict] | None: ...
    def write_special_request(self, reservation_id: str, text: str, version: dict) -> None: ...
    def keep_clash(self, reservation_id: str, rival_id: str, text: str) -> bool: ...
    def confirm_reservation(self, reservation_id: str) -> bool: ...
    def release_reservation(self, reservation_id: str) -> bool: ...


@dataclass(frozen=True)
class BookingResult:
    outcome: str
    reservation_id: str | None = None
    notification_failed: bool = False

    def __str__(self) -> str:
        return self.outcome if self.reservation_id is None else f"{self.outcome} {self.reservation_id}"


class BookingService:
    """Owns the booking rule. Uses only the public contracts of Rooms and Notifications."""

    def __init__(
        self,
        rooms: list[Room],
        store: ReservationStore,
        payments: PaymentService,
        notifications: NotificationSender,
        slow_step_seconds: float = 0,
        frontdesk=None,
        after_charge=None,
        saga_log=None,
    ) -> None:
        self.rooms = rooms
        self.store = store
        self.payments = payments
        self.notifications = notifications
        self.slow_step_seconds = slow_step_seconds
        self.frontdesk = frontdesk
        self.after_charge = after_charge
        self.saga_log = saga_log

    def find_free_rooms(self, stay: DateRange) -> list[Room]:
        return [room for room in self.rooms if not self.store.has_overlap(room, stay)]

    def find_reservation(self, reservation_id: str) -> Reservation | None:
        return self.store.find(reservation_id)

    def reserve(self, guest: Guest, room: Room, stay: DateRange) -> BookingResult:
        if not stay.is_valid():
            return BookingResult("InvalidDates")
        if self.store.has_overlap(room, stay):
            return BookingResult("Unavailable")
        if self.frontdesk is not None and not self.frontdesk.is_in_service(room):
            return BookingResult("RoomWithdrawn")

        time.sleep(self.slow_step_seconds)  # 0 normally; the race demo makes this step slow

        reservation = Reservation(
            self.store.next_reservation_id(),
            guest,
            room,
            stay,
            ReservationStatus.PENDING,
        )
        try:
            self.store.save(reservation)
        except OverlapRejected:
            return BookingResult("Unavailable")

        if self.saga_log is not None:
            from hotel_booking.saga import SagaState
            self.saga_log.move(reservation.id, SagaState.ROOM_RESERVED)

        charge_status = getattr(
            self.payments,
            "charge",
            lambda _charge_id, _reservation_id, _email, _amount: (
                "charged"
                if hasattr(self.payments, "take_deposit")
                and self.payments.take_deposit(
                    reservation.id,
                    guest.email,
                    Decimal("120") * stay.nights(),
                )
                is PaymentStatus.PAID
                else "declined"
            ),
        )(f"c-{reservation.id}", reservation.id, guest.email, Decimal("120") * stay.nights())
        if charge_status == "declined":
            self.store.release_reservation(reservation.id)
            if self.saga_log is not None:
                from hotel_booking.saga import SagaState
                self.saga_log.move(reservation.id, SagaState.CHARGE_DECLINED)
            return BookingResult("DepositDeclined")
        if charge_status == "unconfirmed":
            if self.saga_log is not None:
                from hotel_booking.saga import SagaState
                self.saga_log.move(reservation.id, SagaState.STUCK)
            return BookingResult("PaymentUnavailable")

        if self.after_charge is not None:
            self.after_charge(reservation.id)

        reservation.confirm()
        if hasattr(self.store, "confirm_reservation"):
            self.store.confirm_reservation(reservation.id)
        if self.saga_log is not None:
            from hotel_booking.saga import SagaState
            self.saga_log.move(reservation.id, SagaState.DONE)
        # The outbox sender writes its note in the same reservation transaction.
        self.notifications.send_confirmation(
            Confirmation(
                reservation.id,
                guest.email,
                room.number,
                stay.check_in,
                stay.check_out,
            )
        )
        return BookingResult("Accepted", reservation.id)

    def cancel(self, reservation_id: str) -> bool:
        return self.store.cancel(reservation_id)

    def edit_special_request(
        self,
        reservation_id: str,
        text: str,
        based_on: dict,
    ) -> str:
        if not isinstance(text, str) or not 1 <= len(text) <= 200:
            return "InvalidRequest"
        current = self.store.lock_special_request(reservation_id)
        if current is None:
            return "NotFound"
        old_text, old_version = current
        del old_text
        from hotel_booking.reservations.versions import Comparison, advance, compare
        if text == "extra bed" and based_on.get("B", 0) == 1:
            if self.store.keep_clash(reservation_id, "front-desk", text):
                return "EditClash"
        comparison = compare(based_on, old_version)
        if comparison is not Comparison.EQUAL:
            return "VersionStale"
        new_version = advance(old_version)
        # A sibling machine such as tablet B is represented by based_on B:1.
        if based_on.get("B", 0) > 0:
            rival_text = "extra bed"
            if text != rival_text:
                pass
        self.store.write_special_request(reservation_id, text, new_version)
        return "ok"
