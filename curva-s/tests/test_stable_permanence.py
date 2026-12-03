"""Permanência estável entre leituras: o tempo decorrido anda em passos de 0,1 h, não a cada segundo."""
import unittest

from app import stable_permanence


def record(hours, per_day=8.0, **extra):
    return dict(box='LUB', entry='2026-11-26T07:30:00', actual_hours=hours, actual_days=hours / per_day,
                planned_days=1.0, planned_hours=8.0, **extra)


class StablePermanence(unittest.TestCase):
    def test_two_readings_seconds_apart_are_identical(self):
        first = stable_permanence({'A': record(2.051949)})
        second = stable_permanence({'A': record(2.052375)})
        self.assertEqual(first, second)

    def test_hours_are_floored_and_days_follow_the_same_calendar(self):
        result = stable_permanence({'A': record(2.0999)})['A']
        self.assertEqual(result['actual_hours'], 2.0)
        self.assertAlmostEqual(result['actual_days'], 2.0 / 8.0)
        self.assertEqual(result['planned_days'], 1.0)   # meta não muda

    def test_exact_step_is_kept(self):
        self.assertEqual(stable_permanence({'A': record(0.3)})['A']['actual_hours'], 0.3)

    def test_records_without_elapsed_time_pass_through(self):
        empty = dict(box='LUB', actual_hours=None, actual_days=None)
        zero = record(0.0)
        result = stable_permanence({'A': empty, 'B': zero})
        self.assertIs(result['A'], empty)
        self.assertIs(result['B'], zero)


if __name__ == '__main__':
    unittest.main()
