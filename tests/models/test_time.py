import unittest
from garminworkouts.models.time import Time


class TestTime(unittest.TestCase):

    def test_to_seconds_positive(self) -> None:
        t = Time("01:30:45")
        self.assertEqual(t.to_seconds(), 5445)

    def test_to_seconds_negative(self) -> None:
        t = Time("00:00:00")
        self.assertEqual(t.to_seconds(), 0)

    def test_to_str_positive(self) -> None:
        self.assertEqual(Time.to_str(3661), "1:01:01")

    def test_to_str_negative(self) -> None:
        self.assertNotEqual(Time.to_str(3600), "1:00:01")


class TestParseSecondsCache(unittest.TestCase):

    def setUp(self) -> None:
        from garminworkouts.models.time import parse_seconds
        self.parse_seconds = parse_seconds
        parse_seconds.cache_clear()

    def test_same_result_cached_and_uncached(self) -> None:
        first = self.parse_seconds("1:02:03")
        second = self.parse_seconds("1:02:03")
        self.assertEqual((first, second), (3723, 3723))
        self.assertEqual(self.parse_seconds.cache_info().hits, 1)

    def test_distinct_strings_do_not_collide(self) -> None:
        self.assertEqual(self.parse_seconds("5:30"), 330)
        self.assertEqual(self.parse_seconds("5:31"), 331)
        self.assertEqual(self.parse_seconds("05:30"), 330)

    def test_invalid_input_raises_every_time(self) -> None:
        for _ in range(3):
            with self.assertRaises(ValueError):
                self.parse_seconds("1:61")
            with self.assertRaises(ValueError):
                self.parse_seconds("1:2:3:4")
