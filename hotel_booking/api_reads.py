"""P12: route reads between the replica and primary."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Callable

from flask import Request, Response

COOKIE_NAME = "hotel-wrote-at"
READ_FROM_HEADER = "Hotel-Read-From"

_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_ONE_MS = timedelta(milliseconds=1)
_LATEST_MS = (datetime.max.replace(tzinfo=timezone.utc) - _EPOCH) // _ONE_MS
_WHOLE_MS = re.compile(f"[0-9]{{1,{len(str(_LATEST_MS))}}}")


class ReadFrom(Enum):
    REPLICA = "replica"
    PRIMARY = "primary"


@dataclass(frozen=True)
class ReadAnswer:
    result: Response
    read_from: ReadFrom


def answered(read_answer: ReadAnswer) -> Response:
    read_answer.result.headers[READ_FROM_HEADER] = read_answer.read_from.value
    return read_answer.result


class ReadYourWrites:
    def __init__(self, now: Callable[[], datetime], window: timedelta) -> None:
        self._now = now
        self.window = window

    def remember(self, response: Response) -> None:
        wrote_at_ms = (self._now() - _EPOCH) // _ONE_MS
        response.set_cookie(
            COOKIE_NAME,
            str(wrote_at_ms),
            max_age=int(self.window // timedelta(seconds=1)),
            path="/",
            samesite="Lax",
            httponly=True,
        )

    def choose(self, request: Request) -> ReadFrom:
        text = request.cookies.get(COOKIE_NAME)
        if text is None or not _WHOLE_MS.fullmatch(text) or int(text) > _LATEST_MS:
            return ReadFrom.REPLICA
        age = self._now() - (_EPOCH + timedelta(milliseconds=int(text)))
        return ReadFrom.PRIMARY if age < self.window else ReadFrom.REPLICA
