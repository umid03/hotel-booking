from __future__ import annotations

import logging
import queue
import threading

from hotel_booking.notifications import Confirmation, NotificationCounts, NotificationSender

_LOGGER = logging.getLogger(__name__)


class EmailNotificationSender:
    """Simulated sender with a configurable delay and thread-safe sent count."""

    def __init__(self, send_seconds: float = 0) -> None:
        self.sent = 0
        self._send_seconds = send_seconds
        self._lock = threading.Lock()

    def send_confirmation(self, confirmation: Confirmation) -> None:
        del confirmation
        if self._send_seconds:
            threading.Event().wait(self._send_seconds)
        with self._lock:
            self.sent += 1


class SmsNotificationSender:
    """Simulated, like the email sender."""

    def __init__(self) -> None:
        self.sent = 0

    def send_confirmation(self, confirmation: Confirmation) -> None:
        self.sent += 1


class QueuedNotificationSender:
    """Accept confirmations quickly and deliver them with bounded background work."""

    def __init__(
        self,
        sender: NotificationSender,
        capacity: int = 10,
        workers: int = 1,
    ) -> None:
        if capacity < 1:
            raise ValueError("Notification queue capacity must be positive.")
        if workers < 1:
            raise ValueError("Notification worker count must be positive.")
        self._sender = sender
        self._queue: queue.Queue[Confirmation] = queue.Queue(maxsize=capacity)
        self._lock = threading.Lock()
        self._accepted = 0
        self._rejected = 0
        self._completed = 0
        self._queued = 0
        self._stopping = threading.Event()
        self._workers = [
            threading.Thread(
                target=self._drain,
                name=f"notifications-{number}",
                daemon=True,
            )
            for number in range(1, workers + 1)
        ]
        for worker in self._workers:
            worker.start()

    def send_confirmation(self, confirmation: Confirmation) -> None:
        with self._lock:
            if self._stopping.is_set():
                self._rejected += 1
                return
            try:
                self._queue.put_nowait(confirmation)
            except queue.Full:
                self._rejected += 1
                return
            self._accepted += 1
            self._queued += 1

    def counts(self) -> NotificationCounts:
        with self._lock:
            return NotificationCounts(
                accepted=self._accepted,
                rejected=self._rejected,
                completed=self._completed,
                queued=self._queued,
            )

    def close(self, drain: bool = True) -> None:
        if drain:
            self._queue.join()
        self._stopping.set()
        for worker in self._workers:
            worker.join(timeout=5)
        if any(worker.is_alive() for worker in self._workers):
            raise RuntimeError("Notification worker did not stop within five seconds.")

    def _drain(self) -> None:
        while not self._stopping.is_set():
            try:
                confirmation = self._queue.get(timeout=0.05)
            except queue.Empty:
                continue
            with self._lock:
                self._queued -= 1
            completed = False
            try:
                self._sender.send_confirmation(confirmation)
                completed = True
            except Exception:
                _LOGGER.exception(
                    "Could not send confirmation for reservation %s.",
                    confirmation.reservation_id,
                )
            finally:
                with self._lock:
                    if completed:
                        self._completed += 1
                self._queue.task_done()
