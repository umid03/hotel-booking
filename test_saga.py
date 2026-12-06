import unittest
from decimal import Decimal
from datetime import date

from hotel_booking.reservations import DateRange, Guest
from hotel_booking.reservations.domain import Reservation
from hotel_booking.reservations.internal import InMemoryReservationStore
from hotel_booking.rooms import Room
from hotel_booking.saga import BookingSaga, SagaState


class Payments:
    def __init__(self, status: str = "charged") -> None:
        self.status = status
        self.charged = []
        self.refunded = []
        self._charges = set()

    def charge(self, charge_id, reservation_id, guest_email, amount):
        if charge_id not in self._charges:
            self._charges.add(charge_id)
            self.charged.append((charge_id, reservation_id, guest_email, amount))
        return self.status

    def refund(self, charge_id, guest_email):
        self.refunded.append((charge_id, guest_email))
        return "refunded"


class Rooms:
    def __init__(self, in_service: bool = True) -> None:
        self.in_service = in_service

    def is_in_service(self, room: Room) -> bool:
        return self.in_service


class SagaTests(unittest.TestCase):
    def make_reservation(self, guest=Guest("Maya", "maya@example.com")):
        return Reservation(
            "R101",
            guest,
            Room("R7", "Standard"),
            DateRange(date(2026, 11, 12), date(2026, 11, 14)),
        )

    def test_good_booking_is_done(self) -> None:
        store = InMemoryReservationStore()
        reservation = self.make_reservation()
        saga = BookingSaga(store, Payments("charged"), Rooms(True))
        self.assertEqual(SagaState.DONE, saga.drive(reservation, Decimal("240")))

    def test_declined_deposit_compensates(self) -> None:
        store = InMemoryReservationStore()
        reservation = self.make_reservation(Guest("Ali", "ali@example.com"))
        saga = BookingSaga(store, Payments("declined"), Rooms(True))
        self.assertEqual(SagaState.CHARGE_DECLINED, saga.drive(reservation, Decimal("240")))

    def test_room_withdrawn_is_compensated(self) -> None:
        store = InMemoryReservationStore()
        reservation = self.make_reservation()
        saga = BookingSaga(store, Payments("charged"), Rooms(False))
        self.assertEqual(SagaState.COMPENSATED, saga.drive(reservation, Decimal("240")))

    def test_closed_card_is_stuck(self) -> None:
        store = InMemoryReservationStore()
        reservation = self.make_reservation(Guest("Nora", "nora@example.com"))
        saga = BookingSaga(store, Payments("unconfirmed"), Rooms(True))
        self.assertEqual(SagaState.STUCK, saga.drive(reservation, Decimal("240")))

    def test_resume_after_crash_records_one_charge(self) -> None:
        store = InMemoryReservationStore()
        payments = Payments("charged")
        reservation = self.make_reservation()
        saga = BookingSaga(store, payments, Rooms(True))
        saga.drive(reservation, Decimal("240"))
        saga.drive(reservation, Decimal("240"))
        self.assertEqual(1, len(payments.charged))
