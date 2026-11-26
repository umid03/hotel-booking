from __future__ import annotations

import json
from typing import TYPE_CHECKING, Protocol

from hotel_booking.reservations import DateRange

if TYPE_CHECKING:
    from redis import Redis


class KeyValueStore(Protocol):
    def get(self, key: str) -> str | None: ...
    def set(self, key: str, value: str, ttl_seconds: int) -> None: ...
    def increment(self, key: str) -> int: ...


class RedisKeyValueStore:
    def __init__(self, client: Redis) -> None:
        self._client = client

    def get(self, key: str) -> str | None:
        return self._client.get(key)

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        self._client.set(key, value, ex=ttl_seconds)

    def increment(self, key: str) -> int:
        return int(self._client.incr(key))


class AvailabilityCache:
    TTL_SECONDS = 30
    VERSION_KEY = "availability:version"

    def __init__(self, store: KeyValueStore) -> None:
        self._store = store

    def get(self, stay: DateRange) -> tuple[list[dict[str, str]] | None, str]:
        version = self._store.get(self.VERSION_KEY) or "0"
        value = self._store.get(self._key(stay, version))
        if value is None:
            return None, version

        decoded = json.loads(value)
        if not isinstance(decoded, list):
            raise ValueError("Cached availability must be a list.")

        rooms: list[dict[str, str]] = []
        for room in decoded:
            if (
                not isinstance(room, dict)
                or not isinstance(room.get("number"), str)
                or not isinstance(room.get("type"), str)
            ):
                raise ValueError("Cached room entries must contain string number and type.")
            rooms.append({"number": room["number"], "type": room["type"]})
        return rooms, version

    def set(self, stay: DateRange, rooms: list[dict[str, str]], version: str) -> None:
        value = json.dumps(rooms, separators=(",", ":"))
        self._store.set(self._key(stay, version), value, self.TTL_SECONDS)

    def invalidate(self) -> None:
        self._store.increment(self.VERSION_KEY)

    def _key(self, stay: DateRange, version: str) -> str:
        return (
            f"availability:{version}:"
            f"{stay.check_in.isoformat()}:{stay.check_out.isoformat()}"
        )
