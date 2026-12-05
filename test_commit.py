import unittest

from hotel_booking.api_commit import Outcome, TwoPhaseCommit


class RecordingParticipant:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    def prepare(self, gid: str) -> None:
        self.events.append(f"PREPARE {gid}")

    def commit_prepared(self, gid: str) -> None:
        self.events.append(f"COMMIT {gid}")

    def rollback_prepared(self, gid: str) -> None:
        self.events.append(f"ROLLBACK {gid}")


class RecordingLog:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.decision = None

    def write(self, reservation_id: str, decision: Outcome) -> None:
        self.decision = decision
        self.events.append(f"DECISION {reservation_id} {decision.value}")


class TwoPhaseCommitTests(unittest.TestCase):
    def test_yes_yes_commits_both_in_the_required_order(self) -> None:
        events: list[str] = []
        booking = RecordingParticipant(events)
        payment = RecordingParticipant(events)
        log = RecordingLog(events)
        coordinator = TwoPhaseCommit(booking, payment, log)

        outcome = coordinator.coordinate("booking-R901", "payment-R901", "R901")

        self.assertEqual(Outcome.COMMIT, outcome)
        self.assertEqual(
            [
                "PREPARE booking-R901",
                "PREPARE payment-R901",
                "DECISION R901 commit",
                "COMMIT booking-R901",
                "COMMIT payment-R901",
            ],
            events,
        )

    def test_payment_no_aborts_both_in_the_required_order(self) -> None:
        events: list[str] = []
        booking = RecordingParticipant(events)
        payment = RecordingParticipant(events)
        log = RecordingLog(events)
        coordinator = TwoPhaseCommit(booking, payment, log)

        outcome = coordinator.abort("booking-R902", "payment-R902", "R902")

        self.assertEqual(Outcome.ABORT, outcome)
        self.assertEqual(
            [
                "PREPARE booking-R902",
                "PREPARE payment-R902",
                "DECISION R902 abort",
                "ROLLBACK booking-R902",
                "ROLLBACK payment-R902",
            ],
            events,
        )
