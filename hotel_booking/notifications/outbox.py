from __future__ import annotations

import json
from dataclasses import dataclass

import psycopg

from hotel_booking.notifications import Confirmation, NotificationSender


@dataclass(frozen=True)
class Note:
    id: int
    reservation_id: str
    event: str
    payload: dict


class OutboxNotificationSender(NotificationSender):
    def __init__(self, connection: psycopg.Connection) -> None:
        self._connection = connection

    def send_confirmation(self, confirmation: Confirmation) -> None:
        payload = {
            "reservationId": confirmation.reservation_id,
            "guestEmail": confirmation.guest_email,
            "room": confirmation.room_number,
            "checkIn": confirmation.check_in.isoformat(),
            "checkOut": confirmation.check_out.isoformat(),
        }
        self._connection.execute(
            """
            INSERT INTO outbox (reservation_id, event, payload)
            VALUES (%s, 'reservation.confirmed', %s::jsonb)
            """,
            (confirmation.reservation_id, json.dumps(payload)),
        )


class PostgresOutbox:
    def __init__(self, connection: psycopg.Connection) -> None:
        self._connection = connection

    def next_unsent(self) -> Note | None:
        row = self._connection.execute(
            """
            SELECT id, reservation_id, event, payload
            FROM outbox
            WHERE NOT sent
            ORDER BY id
            FOR UPDATE SKIP LOCKED
            LIMIT 1
            """,
        ).fetchone()
        if row is None:
            return None
        return Note(
            row["id"],
            row["reservation_id"],
            row["event"],
            row["payload"],
        )

    def mark_sent(self, note_id: int) -> None:
        self._connection.execute(
            "UPDATE outbox SET sent=true WHERE id=%s",
            (note_id,),
        )


class OutboxRelay:
    def __init__(self, outbox: PostgresOutbox, broker, before_mark=None) -> None:
        self.outbox = outbox
        self.broker = broker
        self.before_mark = before_mark

    def relay_one(self) -> bool:
        note = self.outbox.next_unsent()
        if note is None:
            return False
        self.broker.publish(note)
        if self.before_mark is not None:
            self.before_mark()
        self.outbox.mark_sent(note.id)
        return True
