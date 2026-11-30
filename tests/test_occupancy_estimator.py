from __future__ import annotations

import unittest

from CSRC.occupancy.occupancy_estimator import OccupancyEstimator


class OccupancyEstimatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.estimator = OccupancyEstimator(motion_hold_seconds=300.0)


    def test_unknown(self) -> None:
        self.assertIsNone(self.estimator.estimate(now=0.0))


    def test_occupied_true(self):
        self.estimator.update_occupancy(True)
        self.assertTrue(self.estimator.estimate(now=999.9))


    def test_recent_motion_overrides_false(self):
        self.estimator.update_occupancy(False)
        self.estimator.update_motion(True, now=100.0)

        self.assertTrue(self.estimator.estimate(now=399.9))
        self.assertFalse(self.estimator.estimate(now=400.0))


    def test_motion_false_does_not_clear_recent_motion(self):
        self.estimator.update_occupancy(False)
        self.estimator.update_motion(True, now=100.0)
        self.estimator.update_motion(False, now=150.0)

        self.assertTrue(self.estimator.estimate(now=399.9))
        self.assertFalse(self.estimator.estimate(now=400.0))


    def test_invalid(self):
        with self.assertRaises(ValueError):
            OccupancyEstimator(motion_hold_seconds=0.0)


if __name__ == "__main__":
    unittest.main()
