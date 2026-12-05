from __future__ import annotations

import os
from enum import Enum
from typing import Protocol

import psycopg
from psycopg import sql


class Outcome(Enum):
    COMMIT = "commit"
    ABORT = "abort"


class Participant(Protocol):
    def prepare(self, gid: str) -> None: ...
    def commit_prepared(self, gid: str) -> None: ...
    def rollback_prepared(self, gid: str) -> None: ...


class DecisionLog(Protocol):
    def write(self, reservation_id: str, decision: Outcome) -> None: ...


class PostgresParticipant:
    def __init__(
        self,
        connection: psycopg.Connection,
        database_url: str | None = None,
    ) -> None:
        self._connection = connection
        self._database_url = database_url

    def prepare(self, gid: str) -> None:
        self._connection.execute(
            sql.SQL("PREPARE TRANSACTION {}").format(sql.Literal(gid))
        )

    def commit_prepared(self, gid: str) -> None:
        if self._database_url is None:
            self._connection.execute(
                sql.SQL("COMMIT PREPARED {}").format(sql.Literal(gid))
            )
            return
        with psycopg.connect(self._database_url, autocommit=True) as connection:
            connection.execute(
                sql.SQL("COMMIT PREPARED {}").format(sql.Literal(gid))
            )

    def rollback_prepared(self, gid: str) -> None:
        if self._database_url is None:
            self._connection.execute(
                sql.SQL("ROLLBACK PREPARED {}").format(sql.Literal(gid))
            )
            return
        with psycopg.connect(self._database_url, autocommit=True) as connection:
            connection.execute(
                sql.SQL("ROLLBACK PREPARED {}").format(sql.Literal(gid))
            )


class PostgresDecisionLog:
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url

    def write(self, reservation_id: str, decision: Outcome) -> None:
        with psycopg.connect(self._database_url) as connection:
            connection.execute(
                """
                INSERT INTO decisions (reservation_id, decision)
                VALUES (%s, %s)
                """,
                (reservation_id, decision.value),
            )


class TwoPhaseCommit:
    def __init__(
        self,
        booking: Participant,
        payment: Participant,
        log: DecisionLog,
        between_phases=None,
    ) -> None:
        self.booking = booking
        self.payment = payment
        self.log = log
        self.between_phases = between_phases

    def coordinate(
        self,
        booking_gid: str,
        payment_gid: str,
        reservation_id: str,
        take_payment: bool = True,
    ) -> Outcome:
        self.booking.prepare(booking_gid)
        if take_payment:
            self.payment.prepare(payment_gid)
        if self.between_phases is not None:
            self.between_phases()

        outcome = Outcome.COMMIT
        self.log.write(reservation_id, outcome)
        self.booking.commit_prepared(booking_gid)
        if take_payment:
            self.payment.commit_prepared(payment_gid)
        return outcome

    def abort(
        self,
        booking_gid: str,
        payment_gid: str,
        reservation_id: str,
        take_payment: bool = True,
    ) -> Outcome:
        outcome = Outcome.ABORT
        self.booking.prepare(booking_gid)
        if take_payment:
            self.payment.prepare(payment_gid)
        self.log.write(reservation_id, outcome)
        self.booking.rollback_prepared(booking_gid)
        if take_payment:
            self.payment.rollback_prepared(payment_gid)
        return outcome
