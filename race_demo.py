import threading
import time


class BookingService:
    def __init__(self) -> None:
        self.bookings = []

    def book(self, guest_name: str, room: str, check_in: str, check_out: str):
        for booking in self.bookings:
            if (
                booking["room"] == room
                and check_in < booking["check_out"]
                and booking["check_in"] < check_out
            ):
                return None
        booking = {
            "guest": guest_name,
            "room": room,
            "check_in": check_in,
            "check_out": check_out,
        }
        time.sleep(0.1)
        self.bookings.append(booking)
        return booking


service = BookingService()
results = []
threads = [
    threading.Thread(target=lambda: results.append(service.book("Maya", "R7", "2026-11-12", "2026-11-14"))),
    threading.Thread(target=lambda: results.append(service.book("Omar", "R7", "2026-11-13", "2026-11-15"))),
]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()

print("Double booking!" if sum(result is not None for result in results) == 2 else "Only one guest has R7.")
