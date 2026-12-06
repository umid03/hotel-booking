import unittest

from hotel_booking.reservations.versions import Comparison, advance, compare


class VersionTests(unittest.TestCase):
    def test_equal_versions(self) -> None:
        self.assertEqual(Comparison.EQUAL, compare({"A": 1}, {"A": 1}))

    def test_advance_increments_machine_a(self) -> None:
        self.assertEqual({"A": 2, "B": 1}, advance({"A": 1, "B": 1}))

    def test_less_and_greater_versions(self) -> None:
        self.assertEqual(Comparison.LESS, compare({"A": 1}, {"A": 2}))
        self.assertEqual(Comparison.GREATER, compare({"A": 2}, {"A": 1}))

    def test_concurrent_versions(self) -> None:
        self.assertEqual(
            Comparison.CONCURRENT,
            compare({"A": 1, "B": 0}, {"A": 0, "B": 1}),
        )
