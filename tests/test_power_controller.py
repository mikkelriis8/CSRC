from __future__ import annotations

import unittest

from CSRC.power.power_controller import PowerController, PowerMode


class PowerControllerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.controller = PowerController(power_threshold_kwh=30.0)

    def test_power_exceeds_threshold(self) -> None:
        decision = self.controller.decide(power_kwh=35.0)

        self.assertEqual(PowerMode.EXCEEDED, decision.mode)
        self.assertEqual("kWh above threshold", decision.reason)

    def test_power_below_threshold(self) -> None:
        decision = self.controller.decide(power_kwh=20.0)

        self.assertEqual(PowerMode.NORMAL, decision.mode)
        self.assertEqual("kWh under threshold", decision.reason)

    def test_power_at_threshold(self) -> None:
        decision = self.controller.decide(power_kwh=30.0)

        self.assertEqual(PowerMode.NORMAL, decision.mode)
        self.assertEqual("kWh under threshold", decision.reason)

    def test_power_at_zero(self) -> None:
        decision = self.controller.decide(power_kwh=0.0)

        self.assertEqual(PowerMode.OFF, decision.mode)
        self.assertEqual("kWh is zero", decision.reason)

    def test_invalid_threshold(self) -> None:
        with self.assertRaises(ValueError):
            PowerController(power_threshold_kwh=-1.0)

if __name__ == "__main__":
    unittest.main()



