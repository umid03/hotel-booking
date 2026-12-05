from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum

from hotel_booking.rooms import Room


@dataclass(frozen=True)
class DateRange:
    check_in: date
    check_out: date

    def is_valid(self) -> bool:
        return self.check_out > self.check_in

    def nights(self) -> int:
        return (self.check_out - self.check_in).days


@dataclass(frozen=True)
class Guest:
    name: str
    email: str


class ReservationStatus(Enum):
    PENDING = "Pending"
    CONFIRMED = "Confirmed"
    CANCELLED = "Cancelled"


@dataclass
class Reservation:
    id: str
    guest: Guest
    room: Room
    stay: DateRange
    status: ReservationStatus = ReservationStatus.CONFIRMED

    def blocks(self, room: Room, stay: DateRange) -> bool:
        return (
            self.status in (ReservationStatus.PENDING, ReservationStatus.CONFIRMED)
            and self.room == room
            and stay.check_in < self.stay.check_out
            and self.stay.check_in < stay.check_out
        )

    def cancel(self) -> bool:
        if self.status is not ReservationStatus.CONFIRMED:
            return False
        self.status = ReservationStatus.CANCELLED
        return True

    def confirm(self) -> None:
        self.status = ReservationStatus.CONFIRMED

    def release(self) -> None:
        if self.status is ReservationStatus.PENDING:
            self.status = ReservationStatus.CANCELLED
