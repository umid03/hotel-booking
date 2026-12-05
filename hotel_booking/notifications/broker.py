from __future__ import annotations

import json

import redis


STREAM = "notes"
GROUP = "email"
CONSUMER = "hotel"


class RedisNoteBroker:
    def __init__(
        self,
        host: str = "localhost",
        port: int = 6380,
        timeout: float = 2,
    ) -> None:
        self._redis = redis.Redis(
            host=host,
            port=port,
            socket_connect_timeout=timeout,
            socket_timeout=timeout,
            decode_responses=True,
        )
        self._ensure_group()

    def _ensure_group(self) -> None:
        try:
            self._redis.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
        except redis.ResponseError as error:
            if "BUSYGROUP" not in str(error):
                raise

    def publish(self, note) -> str:
        return self._redis.xadd(
            STREAM,
            {"note": json.dumps({
                "id": note.id,
                "reservationId": note.reservation_id,
                "event": note.event,
                "payload": note.payload,
            })},
        )
