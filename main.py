# main.py
"""P07 - Hotel booking as a web app backed by PostgreSQL.

python main.py          -> the web app at http://localhost:5080
python main.py --demo   -> the P06 console demo
python main.py --race   -> two guests book the same room at the same moment
"""
from __future__ import annotations

import os
import sys
import threading
import time
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone

from hotel_booking.notifications.internal import (
    EmailNotificationSender,
    QueuedNotificationSender,
)
from hotel_booking.notifications.outbox import (
    OutboxNotificationSender,
    OutboxRelay,
    PostgresOutbox,
)
from hotel_booking.notifications.broker import RedisNoteBroker
from hotel_booking.notifications.email_service import EmailService, PostgresEmailLog
from hotel_booking.saga import PostgresSagaLog, SagaState
from hotel_booking.reservations import BookingResult, BookingService, DateRange, Guest
from hotel_booking.reservations.internal import InMemoryReservationStore
from hotel_booking.rooms import Room
from hotel_booking.rooms.internal import InMemoryRoomCatalog

R7 = Room("R7", "Standard")
R8 = Room("R8", "Deluxe")
MAYA = Guest("Maya", "maya@example.com")
OMAR = Guest("Omar", "omar@example.com")
NORA = Guest("Nora", "nora@example.com")

# The wiring: the only app code that imports the internal modules.
CATALOG = InMemoryRoomCatalog([R7, R8])


def nov(check_in: int, check_out: int) -> DateRange:
    return DateRange(date(2026, 11, check_in), date(2026, 11, check_out))


def names(rooms: list[Room]) -> str:
    return ", ".join(room.number for room in rooms)


def run_demo() -> None:
    store = InMemoryReservationStore()
    email = EmailNotificationSender()
    from hotel_booking.payments.internal import SimulatedPaymentService
    service = BookingService(CATALOG.all(), store, SimulatedPaymentService(), email)

    print(f"Free rooms 12-14 Nov: {names(service.find_free_rooms(nov(12, 14)))}")
    print(f"Maya books R7 12-14 Nov: {service.reserve(MAYA, R7, nov(12, 14))}")
    print(f"Omar books R7 13-15 Nov: {service.reserve(OMAR, R7, nov(13, 15))}")
    print(f"Nora books R7 14-16 Nov: {service.reserve(NORA, R7, nov(14, 16))}")
    print(f"Omar books R8 15-15 Nov: {service.reserve(OMAR, R8, nov(15, 15))}")
    print(f"Free rooms 12-14 Nov: {names(service.find_free_rooms(nov(12, 14)))}")
    print(f"Maya cancels R101: {service.cancel('R101')}")
    print(f"Free rooms 12-14 Nov: {names(service.find_free_rooms(nov(12, 14)))}")
    print(f"Confirmation emails sent: {email.sent}")


def run_race() -> None:
    store = InMemoryReservationStore()
    # Each request now spends half a second between checking and saving.
    from hotel_booking.payments.internal import SimulatedPaymentService
    service = BookingService(
        CATALOG.all(),
        store,
        SimulatedPaymentService(),
        EmailNotificationSender(),
        slow_step_seconds=0.5,
    )
    stay = nov(12, 14)
    results: dict[str, BookingResult] = {}

    print("Maya and Omar both book R7 for 12-14 Nov at the same moment...")
    maya_request = threading.Thread(target=lambda: results.update(Maya=service.reserve(MAYA, R7, stay)))
    omar_request = threading.Thread(target=lambda: results.update(Omar=service.reserve(OMAR, R7, stay)))
    maya_request.start()
    time.sleep(0.1)  # Omar clicks a moment after Maya
    omar_request.start()
    maya_request.join()
    omar_request.join()

    print(f"Maya: {results['Maya']}")
    print(f"Omar: {results['Omar']}")
    confirmed = store.count_confirmed(R7, stay)
    print(f"Confirmed reservations for R7 on 12-14 Nov: {confirmed}")
    print("Double booking! Both requests checked before either one saved."
          if confirmed > 1 else "Only one guest has R7.")


def run_web() -> None:
    import psycopg
    from psycopg.rows import dict_row

    from hotel_booking.api import CountingReservationStore, RequestServices, Stats, create_app
    from hotel_booking.api_reads import ReadAnswer, ReadFrom, ReadYourWrites
    from hotel_booking.payments.internal import PostgresPaymentService, SimulatedPaymentService
    from hotel_booking.api_cache import AvailabilityCache, RedisKeyValueStore
    from hotel_booking.reservations.internal import (
        PostgresIdempotencyStore,
        PostgresReservationStore,
    )
    from hotel_booking.rooms.internal import PostgresRoomCatalog
    from hotel_booking.rooms.frontdesk import FrontDesk
    from redis import Redis

    database_url = os.environ.get(
        "DATABASE_URL",
        "postgresql://hotel_booking:hotel_booking_dev@localhost:5432/hotel_booking",
    )
    replica_url = os.environ.get(
        "HOTEL_REPLICA_URL",
        "postgresql://hotel_booking:hotel_booking_dev@localhost:5433/hotel_booking",
    )
    payments_url = os.environ.get(
        "PAYMENTS_DATABASE_URL",
        "postgresql://hotel_booking:hotel_booking_dev@localhost:5434/payments",
    )
    catalog = PostgresRoomCatalog(database_url)
    rooms = catalog.all()
    stats = Stats()
    slow_step_seconds = float(os.environ.get("HOTEL_SLOW_STEP", "0"))
    port = int(os.environ.get("HOTEL_PORT", "5080"))
    email = EmailNotificationSender(
        send_seconds=float(os.environ.get("HOTEL_EMAIL_SECONDS", "0")),
    )

    @contextmanager
    def unit_of_work():
        with psycopg.connect(database_url, row_factory=dict_row) as connection:
            connection.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            store = CountingReservationStore(
                PostgresReservationStore(database_url, connection),
                stats,
            )
            try:
                payment_connection = psycopg.connect(
                    payments_url,
                    row_factory=dict_row,
                    connect_timeout=2,
                )
            except psycopg.OperationalError:
                payment_connection = None
            payments = PostgresPaymentService(payment_connection)
            def after_charge(reservation_id: str) -> None:
                if os.environ.get("HOTEL_CRASH_AFTER_CHARGE") == "1":
                    print(
                        f"Crash after charge: {reservation_id}",
                        flush=True,
                    )
                    os._exit(1)
            yield RequestServices(
                booking=BookingService(
                    rooms,
                    store,
                    payments,
                    OutboxNotificationSender(connection),
                    slow_step_seconds=slow_step_seconds,
                    frontdesk=FrontDesk(connection),
                    after_charge=after_charge,
                    saga_log=PostgresSagaLog(connection),
                ),
                idempotency=PostgresIdempotencyStore(connection),
                hotel_connection=connection,
                payment_connection=payment_connection,
            )
            if payment_connection is not None:
                payment_connection.close()

    redis = Redis(host="localhost", port=6379, decode_responses=True)
    redis.ping()
    cache = AvailabilityCache(RedisKeyValueStore(redis))
    try:
        broker = RedisNoteBroker(
            host="localhost",
            port=int(os.environ.get("HOTEL_BROKER_PORT", "6380")),
            timeout=2,
        )
    except Exception as error:
        broker = None
        print(f"Relay: the broker did not answer ({error})", flush=True)

    if broker is not None:
        def relay_loop() -> None:
            while True:
                try:
                    with psycopg.connect(database_url, row_factory=dict_row) as connection:
                        relay = OutboxRelay(
                            PostgresOutbox(connection),
                            broker,
                            before_mark=lambda: os._exit(1)
                            if os.environ.get("HOTEL_CRASH_BEFORE_MARK") == "1"
                            else None,
                        )
                        relay.relay_one()
                except Exception as error:
                    print(f"Relay: the broker did not answer ({error})", flush=True)
                time.sleep(0.2)

        threading.Thread(target=relay_loop, name="outbox-relay", daemon=True).start()

        def email_loop() -> None:
            with psycopg.connect(database_url, row_factory=dict_row) as connection:
                service = EmailService(
                    broker,
                    PostgresEmailLog(connection),
                )
                while True:
                    service.handle()
                    time.sleep(0.1)

        threading.Thread(target=email_loop, name="email-service", daemon=True).start()
    own_writes = ReadYourWrites(
        lambda: datetime.now(timezone.utc),
        timedelta(seconds=int(os.environ.get("HOTEL_READ_YOUR_WRITES_SECONDS", "5"))),
    )

    def read_on(database: str, work):
        with psycopg.connect(database, row_factory=dict_row, connect_timeout=2) as connection:
            store = CountingReservationStore(
                PostgresReservationStore(database, connection),
                stats,
            )
            service = BookingService(
                rooms,
                store,
                SimulatedPaymentService(),
                EmailNotificationSender(),
            )
            return work(service)

    def reads(wanted: ReadFrom, work):
        if wanted == ReadFrom.REPLICA:
            try:
                result = read_on(replica_url, work)
                return ReadAnswer(result, ReadFrom.REPLICA)
            except psycopg.OperationalError as error:
                print(
                    f"The replica did not answer ({' '.join(str(error).split())}); reading from the primary.",
                    flush=True,
                )
        result = read_on(database_url, work)
        return ReadAnswer(result, ReadFrom.PRIMARY)

    def resume_unfinished() -> None:
        with psycopg.connect(database_url, row_factory=dict_row) as hotel:
            saga_log = PostgresSagaLog(hotel)
            runs = hotel.execute(
                """
                SELECT reservation_id, state
                FROM saga_runs
                WHERE state NOT IN ('done','compensated')
                ORDER BY reservation_id
                """
            ).fetchall()
            for run in runs:
                reservation_id = run["reservation_id"]
                if run["state"] != "room_reserved":
                    continue
                reservation = hotel.execute(
                    """
                    SELECT r.room_number, r.guest_email
                    FROM reservations r
                    WHERE r.id=%s
                    """,
                    (reservation_id,),
                ).fetchone()
                if reservation is None:
                    continue
                room = hotel.execute(
                    "SELECT in_service FROM rooms WHERE room_number=%s",
                    (reservation["room_number"],),
                ).fetchone()
                try:
                    with psycopg.connect(payments_url, row_factory=dict_row) as payments:
                        account = payments.execute(
                            """
                            SELECT a.closed
                            FROM accounts a
                            WHERE a.guest_email=%s
                            """,
                            (reservation["guest_email"],),
                        ).fetchone()
                        charge = payments.execute(
                            "SELECT charge_id, amount FROM charges WHERE reservation_id=%s",
                            (reservation_id,),
                        ).fetchone()
                except psycopg.OperationalError:
                    continue

                if room is not None and not room["in_service"]:
                    if charge is not None:
                        with psycopg.connect(payments_url, row_factory=dict_row) as refund_db:
                            refund_db.execute(
                                "UPDATE charges SET status='refunded' WHERE charge_id=%s",
                                (charge["charge_id"],),
                            )
                            refund_db.execute(
                                "UPDATE accounts SET balance=balance+%s WHERE guest_email=%s",
                                (charge["amount"], reservation["guest_email"]),
                            )
                    hotel.execute(
                        "UPDATE reservations SET status='Cancelled' WHERE id=%s",
                        (reservation_id,),
                    )
                    saga_log.move(reservation_id, SagaState.COMPENSATED)
                    print(
                        f"Recovery: {reservation_id} was room_reserved, now compensated",
                        flush=True,
                    )
                elif account is not None and account["closed"]:
                    saga_log.move(reservation_id, SagaState.STUCK)
                    print(
                        f"Recovery: {reservation_id} was room_reserved, now stuck.",
                        flush=True,
                    )
                    print(
                        f"Note refund r-{reservation_id} refused: the card is closed",
                        flush=True,
                    )
                elif charge is not None:
                    hotel.execute(
                        "UPDATE reservations SET status='Confirmed' WHERE id=%s",
                        (reservation_id,),
                    )
                    saga_log.move(reservation_id, SagaState.DONE)
                    print(
                        f"Recovery: {reservation_id} was room_reserved, now done.",
                        flush=True,
                    )

    resume_unfinished()

    print(f"Serving at http://localhost:{port}", flush=True)
    create_app(
        rooms,
        unit_of_work,
        stats,
        cache,
        None,
        reads,
        own_writes,
    ).run(
        host="127.0.0.1",
        port=port,
        debug=False,
        use_reloader=False,
        threaded=True,
    )


if __name__ == "__main__":
    if "--race" in sys.argv:
        run_race()
    elif "--demo" in sys.argv:
        run_demo()
    else:
        run_web()