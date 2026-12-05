from __future__ import annotations

import json

import psycopg

from hotel_booking.notifications.broker import CONSUMER, GROUP, STREAM


class PostgresEmailLog:
    def __init__(self, connection: psycopg.Connection) -> None:
        self._connection = connection

    def handle_once(self, note_id: int, reservation_id: str, guest_email: str) -> bool:
        result = self._connection.execute(
            """
            INSERT INTO emails (note_id, reservation_id, guest_email)
            VALUES (%s, %s, %s)
            ON CONFLICT (note_id) DO NOTHING
            """,
            (note_id, reservation_id, guest_email),
        )
        self._connection.commit()
        return result.rowcount == 1


class EmailService:
    def __init__(self, broker, log: PostgresEmailLog) -> None:
        self.broker = broker
        self.log = log

    def handle(self) -> bool:
        messages = self.broker._redis.xreadgroup(
            GROUP,
            CONSUMER,
            {STREAM: ">"},
            count=1,
            block=100,
        )
        if not messages:
            return False
        for _stream, entries in messages:
            for message_id, fields in entries:
                note = json.loads(fields["note"])
                payload = note["payload"]
                handled = self.log.handle_once(
                    note["id"],
                    note["reservationId"],
                    payload.get("guestEmail", ""),
                )
                if handled:
                    print(
                        f"Email for {note['reservationId']} sent",
                        flush=True,
                    )
                else:
                    print(
                        f"Note {note['id']} again: already handled",
                        flush=True,
                    )
                self.broker._redis.xack(STREAM, GROUP, message_id)
                return True
        return False
