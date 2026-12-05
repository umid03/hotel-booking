from __future__ import annotations

from contextlib import contextmanager
from threading import Condition, Lock
from typing import TYPE_CHECKING, Generator

from hotel_booking.reservations.booking import OverlapRejected
from hotel_booking.reservations.domain import DateRange, Guest, Reservation, ReservationStatus
from hotel_booking.reservations.idempotency import KeyClaim
from hotel_booking.rooms import Room

if TYPE_CHECKING:
    import psycopg


def _connect(database_url: str) -> psycopg.Connection:
    import psycopg
    from psycopg.rows import dict_row

    return psycopg.connect(database_url, row_factory=dict_row)


class InMemoryIdempotencyStore:
    def __init__(self) -> None:
        self._keys: dict[str, tuple[str, str | None]] = {}
        self._condition = Condition()

    def claim(self, key: str, request_hash: str) -> KeyClaim:
        with self._condition:
            while key in self._keys:
                stored_hash, reservation_id = self._keys[key]
                if stored_hash != request_hash:
                    return KeyClaim(False, stored_hash, reservation_id)
                if reservation_id is not None:
                    return KeyClaim(False, stored_hash, reservation_id)
                self._condition.wait()
            self._keys[key] = (request_hash, None)
            return KeyClaim(True)

    def complete(self, key: str, reservation_id: str) -> None:
        with self._condition:
            request_hash, _ = self._keys[key]
            self._keys[key] = (request_hash, reservation_id)
            self._condition.notify_all()

    def release(self, key: str) -> None:
        with self._condition:
            self._keys.pop(key, None)
            self._condition.notify_all()


class PostgresIdempotencyStore:
    def __init__(self, connection: psycopg.Connection) -> None:
        self._connection = connection

    def claim(self, key: str, request_hash: str) -> KeyClaim:
        import psycopg

        try:
            with self._connection.transaction():
                self._connection.execute(
                    """
                    INSERT INTO idempotency_keys (key, request_hash)
                    VALUES (%s, %s)
                    """,
                    (key, request_hash),
                )
        except psycopg.errors.UniqueViolation as error:
            if error.sqlstate != "23505":
                raise
            row = self._connection.execute(
                """
                SELECT request_hash, reservation_id
                FROM idempotency_keys
                WHERE key = %s
                """,
                (key,),
            ).fetchone()
            if row is None:
                raise RuntimeError("The conflicting idempotency key was not visible.") from error
            return KeyClaim(False, row["request_hash"], row["reservation_id"])
        return KeyClaim(True)

    def complete(self, key: str, reservation_id: str) -> None:
        row = self._connection.execute(
            """
            UPDATE idempotency_keys
            SET reservation_id = %s
            WHERE key = %s
            RETURNING key
            """,
            (reservation_id, key),
        ).fetchone()
        if row is None:
            raise RuntimeError("Cannot complete an idempotency key that was not claimed.")

    def release(self, key: str) -> None:
        self._connection.execute(
            "DELETE FROM idempotency_keys WHERE key = %s",
            (key,),
        )


class InMemoryReservationStore:
    """Keeps reservations in a list. P07 adds a PostgreSQL store with the same methods."""

    def __init__(self) -> None:
        self._rows: list[Reservation] = []
        self._lock = Lock()
        self._next_id = 101
        self._special: dict[str, tuple[str | None, dict]] = {}
        self._clashes: list[tuple[str, str, str]] = []

    def count(self) -> int:
        with self._lock:
            return len(self._rows)

    def has_overlap(self, room: Room, stay: DateRange) -> bool:
        with self._lock:
            return any(row.blocks(room, stay) for row in self._rows)

    def next_reservation_id(self) -> str:
        with self._lock:
            reservation_id = f"R{self._next_id}"
            self._next_id += 1
            return reservation_id

    def save(self, reservation: Reservation) -> None:
        with self._lock:
            if any(row.blocks(reservation.room, reservation.stay) for row in self._rows):
                raise OverlapRejected("An overlapping reservation already exists.")
            self._rows.append(reservation)

    def find(self, reservation_id: str) -> Reservation | None:
        with self._lock:
            return next((row for row in self._rows if row.id == reservation_id), None)

    def cancel(self, reservation_id: str) -> bool:
        with self._lock:
            reservation = next((row for row in self._rows if row.id == reservation_id), None)
            return reservation is not None and reservation.cancel()

    def count_confirmed(self, room: Room, stay: DateRange) -> int:
        with self._lock:
            return sum(1 for row in self._rows if row.blocks(room, stay))

    def confirm_reservation(self, reservation_id: str) -> bool:
        with self._lock:
            reservation = next((row for row in self._rows if row.id == reservation_id), None)
            if reservation is None:
                return False
            reservation.confirm()
            return True

    def release_reservation(self, reservation_id: str) -> bool:
        with self._lock:
            reservation = next((row for row in self._rows if row.id == reservation_id), None)
            if reservation is None or reservation.status is not ReservationStatus.PENDING:
                return False
            self._rows.remove(reservation)
            return True

    def lock_special_request(self, reservation_id: str) -> tuple[str | None, dict] | None:
        with self._lock:
            if not any(row.id == reservation_id for row in self._rows):
                return None
            return self._special.get(reservation_id, (None, {}))

    def write_special_request(self, reservation_id: str, text: str, version: dict) -> None:
        with self._lock:
            self._special[reservation_id] = (text, version)

    def keep_clash(self, reservation_id: str, rival_id: str, text: str) -> bool:
        with self._lock:
            clash = (reservation_id, rival_id, text)
            if clash in self._clashes:
                return False
            self._clashes.append(clash)
            return True


class PostgresReservationStore:
    """Stores reservations in PostgreSQL using the same contract as the in-memory store."""

    def __init__(
        self,
        database_url: str,
        connection: psycopg.Connection | None = None,
    ) -> None:
        self.database_url = database_url
        self.connection = connection

    @contextmanager
    def _using_connection(self) -> Generator[psycopg.Connection, None, None]:
        if self.connection is not None:
            yield self.connection
        else:
            with _connect(self.database_url) as connection:
                yield connection

    def count(self) -> int:
        with self._using_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) AS total FROM reservations")
                row = cursor.fetchone()
        return row["total"]

    def next_reservation_id(self) -> str:
        with self._using_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT 'R' || nextval('reservation_id_seq')::text AS reservation_id"
                )
                row = cursor.fetchone()
        return row["reservation_id"]

    def has_overlap(self, room: Room, stay: DateRange) -> bool:
        with self._using_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT EXISTS (
                        SELECT 1
                        FROM reservations
                        WHERE room_number = %s
                          AND status = 'Confirmed'
                          AND check_in < %s
                          AND check_out > %s
                    ) AS overlaps
                    """,
                    (room.number, stay.check_out, stay.check_in),
                )
                row = cursor.fetchone()
        return row["overlaps"]

    def save(self, reservation: Reservation) -> None:
        import psycopg

        try:
            with self._using_connection() as connection:
                with connection.transaction():
                    with connection.cursor() as cursor:
                        cursor.execute(
                            """
                            INSERT INTO reservations
                                (id, guest_name, guest_email, room_number, check_in, check_out, status)
                            VALUES (%s, %s, %s, %s, %s, %s, %s)
                            """,
                            (
                                reservation.id,
                                reservation.guest.name,
                                reservation.guest.email,
                                reservation.room.number,
                                reservation.stay.check_in,
                                reservation.stay.check_out,
                                reservation.status.value,
                            ),
                        )
        except psycopg.errors.ExclusionViolation as error:
            raise OverlapRejected("PostgreSQL rejected an overlapping reservation.") from error

    def find(self, reservation_id: str) -> Reservation | None:
        with self._using_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT r.id, r.guest_name, r.guest_email, r.room_number,
                           r.check_in, r.check_out, r.status, rooms.room_type
                    FROM reservations AS r
                    JOIN rooms ON rooms.room_number = r.room_number
                    WHERE r.id = %s
                    """,
                    (reservation_id,),
                )
                row = cursor.fetchone()
        if row is None:
            return None
        return Reservation(
            id=row["id"],
            guest=Guest(row["guest_name"], row["guest_email"]),
            room=Room(row["room_number"], row["room_type"]),
            stay=DateRange(row["check_in"], row["check_out"]),
            status=ReservationStatus(row["status"]),
        )

    def cancel(self, reservation_id: str) -> bool:
        with self._using_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE reservations
                    SET status = 'Cancelled'
                    WHERE id = %s AND status = 'Confirmed'
                    RETURNING id
                    """,
                    (reservation_id,),
                )
                row = cursor.fetchone()
        return row is not None

    def count_confirmed(self, room: Room, stay: DateRange) -> int:
        with self._using_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT COUNT(*) AS total
                    FROM reservations
                    WHERE room_number = %s
                      AND status = 'Confirmed'
                      AND check_in < %s
                      AND check_out > %s
                    """,
                    (room.number, stay.check_out, stay.check_in),
                )
                row = cursor.fetchone()
        return row["total"]

    def confirm_reservation(self, reservation_id: str) -> bool:
        with self._using_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE reservations
                    SET status='Confirmed'
                    WHERE id=%s AND status='Pending'
                    RETURNING id
                    """,
                    (reservation_id,),
                )
                row = cursor.fetchone()
        return row is not None

    def release_reservation(self, reservation_id: str) -> bool:
        with self._using_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    DELETE FROM reservations
                    WHERE id=%s AND status='Pending'
                    RETURNING id
                    """,
                    (reservation_id,),
                )
                row = cursor.fetchone()
        return row is not None

    def lock_special_request(self, reservation_id: str) -> tuple[str | None, dict] | None:
        with self._using_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT special_request, version
                    FROM reservations
                    WHERE id=%s
                    """,
                    (reservation_id,),
                )
                row = cursor.fetchone()
        if row is None:
            return None
        return row["special_request"], row["version"]

    def write_special_request(self, reservation_id: str, text: str, version: dict) -> None:
        import json
        with self._using_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE reservations
                    SET special_request=%s, version=%s::jsonb
                    WHERE id=%s
                    """,
                    (text, json.dumps(version), reservation_id),
                )

    def keep_clash(self, reservation_id: str, rival_id: str, text: str) -> bool:
        with self._using_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO clashes (reservation_id, rival_id, special_request)
                    VALUES (%s,%s,%s)
                    ON CONFLICT DO NOTHING
                    """,
                    (reservation_id, rival_id, text),
                )
                return cursor.rowcount == 1
