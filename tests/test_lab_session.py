from __future__ import annotations

import unittest

from CSRC.lab.lab_config import LabConfig
from services.lab_controller.lab_session import LabSession


class LabSessionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.session = LabSession("session1", LabConfig(alert_delay_seconds=5, motion_hold_seconds=5,))


    def test_manual_sensor_updates_use_real_room_logic(self) -> None:
        self.session.apply_sensor("window", False, now=0.0)
        result = self.session.apply_sensor("occupancy", True, now=0.0)

        self.assertTrue(result.after.room_in_use)
        self.assertEqual("auto", result.after.hvac_mode)


    def test_window_alert_uses_lab_delay(self) -> None:
        self.session.apply_sensor("window", True, now=0.0)
        self.session.apply_sensor("occupancy", False, now=0.0)

        self.assertEqual((), self.session.tick(now=4.9).alert_actions)

        result = self.session.tick(now=5.0)

        self.assertEqual(1, len(result.alert_actions))
        self.assertTrue(result.alert_actions[0].active)
        self.assertTrue(result.after.alert_active)
        self.assertEqual("off", result.after.hvac_mode)


    def test_recent_motion_preserves_room_in_use(self) -> None:
        self.session.apply_sensor("window", True, now=0.0)
        self.session.apply_sensor("motion", True, now=0.0)
        result = self.session.apply_sensor("occupancy", False, now=1.0)

        self.assertTrue(result.after.room_in_use)

        expired = self.session.tick(now=5.0)
        self.assertFalse(expired.after.room_in_use)


    def test_reset_returns_room_to_unknown_state(self) -> None:
        self.session.apply_sensor("window", False, now=0.0)
        self.session.apply_sensor("occupancy", True, now=0.0)

        state = self.session.reset()

        self.assertIsNone(state.window_open)
        self.assertIsNone(state.room_in_use)
        self.assertIsNone(state.hvac_mode)
        self.assertFalse(state.alert_active)


    def test_numeric_sensor_rejects_boolean(self) -> None:
        with self.assertRaises(ValueError):
            self.session.apply_sensor("temperature", True)


if __name__ == "__main__":
    unittest.main()
