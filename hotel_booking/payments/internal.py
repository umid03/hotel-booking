from __future__ import annotations

from decimal import Decimal
from threading import Lock

from hotel_booking.payments import PaymentStatus

import psycopg
from psycopg.rows import dict_row


class SimulatedPaymentService:
    def __init__(self) -> None:
        self._lock = Lock()
        self._paid: dict[str, Decimal] = {}
        self._balances: dict[str, Decimal] = {}
        self._balances.setdefault("maya@example.com", Decimal("500"))
        self._balances.setdefault("omar@example.com", Decimal("500"))
        self._balances.setdefault("nora@example.com", Decimal("500"))
        self._balances.setdefault("ali@example.com", Decimal("100"))

    def balance(self, guest_email: str) -> Decimal:
        return self._balances.get(guest_email, Decimal("0"))

    def take_deposit(
        self,
        reservation_id: str,
        guest_email: str,
        amount: Decimal,
    ) -> PaymentStatus:
        with self._lock:
            if amount <= 0:
                return PaymentStatus.DECLINED
            balance = self._balances.setdefault(guest_email, Decimal("500"))
            if "ali@" in guest_email and amount > Decimal("100"):
                return PaymentStatus.DECLINED
            if balance < amount:
                return PaymentStatus.DECLINED
            self._balances[guest_email] = balance - amount
            self._paid[reservation_id] = amount
            return PaymentStatus.PAID


class PostgresPaymentService:
    def __init__(self, connection: psycopg.Connection | None) -> None:
        self._connection = connection

    def take_deposit(
        self,
        reservation_id: str,
        guest_email: str,
        amount: Decimal,
    ) -> PaymentStatus:
        import psycopg
        if self._connection is None:
            return PaymentStatus.UNAVAILABLE

        try:
            with self._connection.cursor() as cursor:
                cursor.execute(
                    "SELECT balance FROM accounts WHERE guest_email = %s",
                    (guest_email,),
                )
                row = cursor.fetchone()
                if row is None:
                    return PaymentStatus.DECLINED
                balance = Decimal(str(row["balance"]))
                if balance < amount:
                    return PaymentStatus.DECLINED
                cursor.execute(
                    "UPDATE accounts SET balance = balance - %s WHERE guest_email = %s",
                    (amount, guest_email),
                )
                cursor.execute(
                    """
                    INSERT INTO payments (reservation_id, guest_email, amount)
                    VALUES (%s, %s, %s)
                    """,
                    (reservation_id, guest_email, amount),
                )
            return PaymentStatus.PAID
        except psycopg.OperationalError:
            return PaymentStatus.UNAVAILABLE
