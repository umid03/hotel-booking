from __future__ import annotations

import time
from decimal import Decimal

import psycopg
from psycopg import sql

HOTEL_URL = "postgresql://hotel_booking:hotel_booking_dev@127.0.0.1:5432/hotel_booking"
PAYMENTS_URL = "postgresql://hotel_booking:hotel_booking_dev@127.0.0.1:5434/payments"
ITERATIONS = 100


def prepare(connection: psycopg.Connection, gid: str) -> None:
    connection.execute(
        sql.SQL("PREPARE TRANSACTION {}").format(sql.Literal(gid))
    )


def commit_prepared(url: str, gid: str) -> None:
    with psycopg.connect(url, autocommit=True) as connection:
        connection.execute(
            sql.SQL("COMMIT PREPARED {}").format(sql.Literal(gid))
        )


def main() -> None:
    ordinary: list[float] = []
    prepared: list[float] = []

    for number in range(ITERATIONS):
        started = time.perf_counter()
        with psycopg.connect(HOTEL_URL) as hotel:
            hotel.execute(
                """
                INSERT INTO reservations
                    (id, guest_name, guest_email, room_number, check_in, check_out, status)
                VALUES (%s, 'Cost', 'cost@example.com', 'R8',
                        DATE '2099-01-01', DATE '2099-01-02', 'Confirmed')
                """,
                (f"C{number}",),
            )
        with psycopg.connect(HOTEL_URL) as hotel:
            hotel.execute("DELETE FROM reservations WHERE id = %s", (f"C{number}",))
        ordinary.append((time.perf_counter() - started) * 1000)

        started = time.perf_counter()
        booking_gid = f"cost-booking-{number}"
        payment_gid = f"cost-payment-{number}"
        with psycopg.connect(HOTEL_URL) as hotel:
            hotel.execute(
                """
                INSERT INTO reservations
                    (id, guest_name, guest_email, room_number, check_in, check_out, status)
                VALUES (%s, 'Cost', 'cost@example.com', 'R8',
                        DATE '2099-02-01', DATE '2099-02-02', 'Confirmed')
                """,
                (f"CP{number}",),
            )
            prepare(hotel, booking_gid)

        with psycopg.connect(PAYMENTS_URL) as payments:
            payments.execute(
                """
                INSERT INTO payments (reservation_id, guest_email, amount)
                VALUES (%s, 'maya@example.com', %s)
                """,
                (f"CP{number}", Decimal("120")),
            )
            prepare(payments, payment_gid)

        commit_prepared(HOTEL_URL, booking_gid)
        commit_prepared(PAYMENTS_URL, payment_gid)
        with psycopg.connect(HOTEL_URL) as hotel:
            hotel.execute("DELETE FROM reservations WHERE id = %s", (f"CP{number}",))
        with psycopg.connect(PAYMENTS_URL) as payments:
            payments.execute(
                "DELETE FROM payments WHERE reservation_id = %s",
                (f"CP{number}",),
            )
        prepared.append((time.perf_counter() - started) * 1000)

    ordinary.sort()
    prepared.sort()

    def median(values: list[float]) -> float:
        middle = len(values) // 2
        return values[middle]

    print(f"Ordinary median: {median(ordinary):.3f} ms")
    print(f"2PC median: {median(prepared):.3f} ms")
    print(f"Difference: {median(prepared) - median(ordinary):.3f} ms")


if __name__ == "__main__":
    main()
