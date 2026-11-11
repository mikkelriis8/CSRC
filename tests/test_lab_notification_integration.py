from __future__ import annotations

import unittest

from CSRC.lab.lab_config import LabConfig
from services.lab_controller.lab_session import LabSession


class LabNotificationIntegrationTests(unittest.TestCase):
    def test_lab_notifications_disabled_by_default(self):
        config = LabConfig(alert_delay_seconds=2, notification_delay_seconds=3)
        session = LabSession("abcd1234", config)
        session.apply_sensor("window", True, now=0)
        session.apply_sensor("occupancy", False, now=0)
        session.tick(now=2)
        self.assertIsNone(session.tick(now=5).notification_action)


    def test_lab_notification_after_both_delays(self):
        config = LabConfig(alert_delay_seconds=2, notification_delay_seconds=3, enable_test_notifications=True)
        session = LabSession("abcd1234", config)
        session.apply_sensor("window", True, now=0)
        session.apply_sensor("occupancy", False, now=0)
        self.assertIsNone(session.tick(now=1.9).notification_action)
        self.assertIsNone(session.tick(now=2).notification_action)
        action = session.tick(now=5).notification_action
        self.assertIsNotNone(action)
        self.assertIsNone(session.tick(now=7).notification_action)


    def test_lab_reset_clears_escalation(self):
        config = LabConfig(alert_delay_seconds=2, notification_delay_seconds=3, enable_test_notifications=True)
        session = LabSession("abcd1234", config)
        session.apply_sensor("window", True, now=0)
        session.apply_sensor("occupancy", False, now=0)
        session.tick(now=2)
        session.reset()
        self.assertIsNone(session.tick(now=5).notification_action)


    def test_config_explicit_opt_in(self):
        self.assertFalse(LabConfig.from_payload({}).enable_test_notifications)
        self.assertTrue(LabConfig.from_payload({"enable_test_notifications": True}).enable_test_notifications)
        with self.assertRaises(ValueError):
            LabConfig.from_payload({"enable_test_notifications": "true"})


if __name__ == "__main__":
    unittest.main()
