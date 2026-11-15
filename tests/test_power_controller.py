from __future__ import annotations

import unittest

from CSRC.power.power_controller import PowerController, PowerMode


class PowerControllerTests(unittest.TestCase):
    def setUp(self):
        self.controller = PowerController(power_threshold_w=1000)


    def test_unknown_stays_unknown(self):
        self.assertIsNone(self.controller.decide(power_w=None))


    def test_off(self):
        self.assertEqual(PowerMode.OFF, self.controller.decide(power_w=0).mode)


    def test_normal_including_threshold(self):
        self.assertEqual(PowerMode.NORMAL, self.controller.decide(power_w=1000).mode)


    def test_high(self):
        result = self.controller.decide(power_w=1200)
        self.assertEqual(PowerMode.HIGH, result.mode)
        self.assertEqual("above_threshold", result.reason)


    def test_invalid_values_rejected(self):
        for value in (-1, True, float("nan"), float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.controller.decide(power_w=value)


    def test_invalid_threshold_rejected(self):
        for value in (-5, 0, float("nan"), True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                PowerController(value)


if __name__ == "__main__":
    unittest.main()
