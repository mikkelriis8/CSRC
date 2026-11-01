from __future__ import annotations

import unittest

from CSRC.lab.lab_config import LabConfig


class LabConfigTests(unittest.TestCase):
    def test_defaults_are_fast_but_valid(self) -> None:
        config = LabConfig()

        self.assertEqual(5.0, config.alert_delay_seconds)
        self.assertEqual(5.0, config.motion_hold_seconds)


    def test_payload_overrides_selected_values(self) -> None:
        config = LabConfig.from_payload(
            {
                "alert_delay_seconds": 2,
                "motion_hold_seconds": 3.5,
            }
        )

        self.assertEqual(2.0, config.alert_delay_seconds)
        self.assertEqual(3.5, config.motion_hold_seconds)
        self.assertEqual(20.0, config.hvac_min_temperature_c)


    def test_invalid_timing_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            LabConfig(alert_delay_seconds=0)


    def test_invalid_hvac_range_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            LabConfig(hvac_min_temperature_c=24, hvac_max_temperature_c=20,)


if __name__ == "__main__":
    unittest.main()
