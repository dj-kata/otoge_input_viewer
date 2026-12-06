import unittest

from src.axis_input import axis_motion_direction


class AxisMotionDirectionTest(unittest.TestCase):
    def test_increasing_axis(self):
        self.assertEqual(axis_motion_direction(0.1, 0.2), 1)

    def test_decreasing_axis(self):
        self.assertEqual(axis_motion_direction(0.2, 0.1), 0)

    def test_increasing_motion_across_wrap(self):
        self.assertEqual(axis_motion_direction(0.99, -0.99), 1)

    def test_decreasing_motion_across_wrap(self):
        self.assertEqual(axis_motion_direction(-0.99, 0.99), 0)

    def test_unchanged_axis(self):
        self.assertEqual(axis_motion_direction(0.2, 0.2), -1)

    def test_initial_direction_is_configurable(self):
        self.assertEqual(axis_motion_direction(None, 0.2), -1)
        self.assertEqual(axis_motion_direction(None, 0.2, initial_direction=1), 1)


if __name__ == "__main__":
    unittest.main()
