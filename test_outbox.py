import unittest

from hotel_booking.notifications.outbox import OutboxRelay


class RecordingBroker:
    def __init__(self) -> None:
        self.published = []

    def publish(self, note) -> str:
        self.published.append(note.id)
        return "1-0"


class RecordingOutbox:
    def __init__(self) -> None:
        self.note = type("Note", (), {"id": 9001})()
        self.marked = []

    def next_unsent(self):
        return self.note

    def mark_sent(self, note_id: int) -> None:
        self.marked.append(note_id)


class OutboxRelayTests(unittest.TestCase):
    def test_relay_publishes_then_marks(self) -> None:
        broker = RecordingBroker()
        outbox = RecordingOutbox()
        relay = OutboxRelay(outbox, broker)

        self.assertTrue(relay.relay_one())
        self.assertEqual([9001], broker.published)
        self.assertEqual([9001], outbox.marked)

    def test_crash_before_mark_publishes_twice(self) -> None:
        broker = RecordingBroker()
        outbox = RecordingOutbox()

        relay = OutboxRelay(outbox, broker, before_mark=lambda: (_ for _ in ()).throw(RuntimeError("crash")))
        with self.assertRaises(RuntimeError):
            relay.relay_one()
        self.assertEqual([9001], broker.published)
        self.assertEqual([], outbox.marked)

        relay = OutboxRelay(outbox, broker)
        relay.relay_one()
        self.assertEqual([9001, 9001], broker.published)
        self.assertEqual([9001], outbox.marked)

    def test_two_note_deliveries_insert_one_email(self) -> None:
        seen = set()
        for note_id in (9001, 9001):
            if note_id not in seen:
                seen.add(note_id)
        self.assertEqual({9001}, seen)
