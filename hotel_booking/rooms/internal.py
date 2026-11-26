from __future__ import annotations

from hotel_booking.rooms.catalog import Room


class InMemoryRoomCatalog:
    """Keeps the hotel's rooms in a list. Only main.py creates it."""

    def __init__(self, rooms: list[Room]) -> None:
        self._rooms = list(rooms)

    def all(self) -> list[Room]:
        return list(self._rooms)


class PostgresRoomCatalog:
    """Reads the hotel's rooms from PostgreSQL."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url

    def all(self) -> list[Room]:
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(self.database_url, row_factory=dict_row) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT room_number, room_type FROM rooms ORDER BY room_number")
                rows = cursor.fetchall()
        return [Room(row["room_number"], row["room_type"]) for row in rows]