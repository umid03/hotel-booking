from __future__ import annotations

from decimal import Decimal
from enum import Enum

import psycopg


class SagaState(Enum):
    ROOM_RESERVED = "room_reserved"
    CHARGE_DECLINED = "declined"
    DONE = "done"
    COMPENSATED = "compensated"
    STUCK = "stuck"


class BookingSaga:
    def __init__(self, hotel_store, payments, rooms) -> None:
        self.hotel_store = hotel_store
        self.payments = payments
        self.rooms = rooms

    def drive(self, reservation, amount: Decimal) -> SagaState:
        if not self.rooms.is_in_service(reservation.room):
            return SagaState.COMPENSATED
        status = self.payments.charge(
            f"c-{reservation.id}",
            reservation.id,
            reservation.guest.email,
            amount,
        )
        if status == "declined":
            reservation.release()
            return SagaState.CHARGE_DECLINED
        if status == "unconfirmed":
            return SagaState.STUCK
        reservation.confirm()
        if hasattr(self.hotel_store, "find") and self.hotel_store.find(reservation.id) is None:
            self.hotel_store.save(reservation)
        return SagaState.DONE


class PostgresSagaLog:
    def __init__(self, connection: psycopg.Connection) -> None:
        self._connection = connection

    def move(self, reservation_id: str, state: SagaState) -> None:
        self._connection.execute(
            """
            INSERT INTO saga_runs (reservation_id, state)
            VALUES (%s, %s)
            ON CONFLICT (reservation_id)
            DO UPDATE SET state=EXCLUDED.state, updated_at=now()
            """,
            (reservation_id, state.value),
        )

    def unfinished(self) -> list[str]:
        rows = self._connection.execute(
            """
            SELECT reservation_id
            FROM saga_runs
            WHERE state NOT IN ('done','compensated')
            ORDER BY reservation_id
            """
        ).fetchall()
        return [row["reservation_id"] for row in rows]
