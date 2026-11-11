from __future__ import annotations

import unittest

from CSRC.room.room_controller import RoomController
from CSRC.room.room_manager import RoomManager


class NotificationEscalationTests(unittest.TestCase):
    def new_room(self):
        return RoomController("111", alert_delay_seconds=5, notification_delay_seconds=10)


    def violation(self, room):
        room.update_window(True, now=0)
        room.update_occupancy(False, now=0)


    def test_alert_then_ten_more_seconds_then_notification(self):
        room = self.new_room()
        self.violation(room)

        self.assertIsNone(room.evaluate_notification(now=4.9))
        self.assertEqual(1, len(room.tick(now=5)))
        self.assertIsNone(room.evaluate_notification(now=14.9))

        action = room.evaluate_notification(now=15)
        self.assertIsNotNone(action)
        self.assertEqual("window_left_open", action.notification_type)


    def test_never_emits_twice_for_same_violation(self):
        room = self.new_room()
        self.violation(room)

        room.tick(now=5)

        self.assertIsNotNone(room.evaluate_notification(now=15))
        self.assertIsNone(room.evaluate_notification(now=16))
        self.assertEqual([], room.tick(now=20))
        self.assertIsNone(room.evaluate_notification(now=20))


    def test_window_close_resets_second_timer(self):
        room = self.new_room()
        self.violation(room)

        room.tick(now=5)
        room.update_window(False, now=12)

        self.assertIsNone(room.evaluate_notification(now=20))
        room.update_window(True, now=21)

        room.tick(now=26)

        self.assertIsNone(room.evaluate_notification(now=35))
        self.assertIsNotNone(room.evaluate_notification(now=36))


    def test_occupancy_return_resets_escalation(self):
        room = self.new_room()
        self.violation(room)

        room.tick(now=5)
        room.update_occupancy(True, now=11)

        self.assertFalse(room.snapshot().alert_active)
        self.assertIsNone(room.evaluate_notification(now=30))
        room.update_occupancy(False, now=31)

        room.tick(now=36)

        self.assertIsNotNone(room.evaluate_notification(now=46))


    def test_motion_return_resets_escalation(self):
        room = RoomController("111", alert_delay_seconds=5, motion_hold_seconds=2, notification_delay_seconds=10)
        self.violation(room)

        room.tick(now=5)
        room.update_motion(True, now=12)

        self.assertFalse(room.snapshot().alert_active)
        self.assertIsNone(room.evaluate_notification(now=15))


    def test_no_notification_without_alert(self):
        room = self.new_room()
        room.update_window(True, now=0)
        room.update_occupancy(True, now=0)

        room.tick(now=50)

        self.assertIsNone(room.evaluate_notification(now=50))


    def test_room_manager_propagates_notification_delay(self):
        mgr = RoomManager(alert_delay_seconds=2, notification_delay_seconds=3)
        room = mgr.get_or_create("111")
        self.violation(room)

        room.tick(now=2)

        self.assertIsNone(room.evaluate_notification(now=4.99))
        self.assertIsNotNone(room.evaluate_notification(now=5))


    def test_reject_invalid_delay(self):
        with self.assertRaises(ValueError):
            RoomController("111", notification_delay_seconds=0)
        with self.assertRaises(ValueError):
            RoomManager(notification_delay_seconds=-1)


if __name__ == "__main__":
    unittest.main()
