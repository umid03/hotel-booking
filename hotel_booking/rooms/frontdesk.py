from __future__ import annotations

from hotel_booking.rooms import Room


class FrontDesk:
    def __init__(self, connection) -> None:
        self._connection = connection

    def is_in_service(self, room: Room) -> bool:
        row = self._connection.execute(
            "SELECT in_service FROM rooms WHERE room_number=%s",
            (room.number,),
        ).fetchone()
        return bool(row and row["in_service"])
