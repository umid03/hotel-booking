from dataclasses import dataclass
from enum import Enum
from typing import Optional


class BookingStatus(Enum):
    CONFIRMED = "Confirmed"
    CANCELLED = "Cancelled"


@dataclass
class Room:
    number: str


@dataclass
class Booking:
    id: str
    guest_name: str
    room: Room
    check_in: str
    check_out: str
    status: BookingStatus = BookingStatus.CONFIRMED

    def overlaps(self, check_in: str, check_out: str) -> bool:
        return check_in < self.check_out and self.check_in < check_out

    def cancel(self) -> None:
        self.status = BookingStatus.CANCELLED


class BookingService:
    def __init__(self) -> None:
        self._bookings: list[Booking] = []

    def book(self, guest_name: str, room: Room, check_in: str, check_out: str) -> Optional[Booking]:
        for booking in self._bookings:
            if (
                booking.status == BookingStatus.CONFIRMED
                and booking.room.number == room.number
                and booking.overlaps(check_in, check_out)
            ):
                return None
        booking = Booking(
            f"R{len([b for b in self._bookings if b.status == BookingStatus.CONFIRMED]) + 101}",
            guest_name,
            room,
            check_in,
            check_out,
        )
        self._bookings.append(booking)
        return booking

    def cancel(self, booking_id: str) -> bool:
        booking = next((b for b in self._bookings if b.id == booking_id), None)
        if booking is None or booking.status == BookingStatus.CANCELLED:
            return False
        booking.cancel()
        return True

    def view(self, booking_id: str) -> Optional[Booking]:
        return next((b for b in self._bookings if b.id == booking_id), None)
