from __future__ import annotations

import unittest

from CSRC.room.room_controller import RoomController


class RoomControllerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.room = RoomController(room_id="111", alert_delay_seconds=300.0, motion_hold_seconds=300.0)


    def test_initial_state_is_unknown_and_no_alert(self) -> None:
        state = self.room.snapshot()

        self.assertIsNone(state.window_open)
        self.assertIsNone(state.occupied)
        self.assertFalse(state.alert_active)


    def test_open_window_while_occupied_is_allowed(self) -> None:
        self.room.update_occupancy(True, now=0.0)
        actions = self.room.update_window(True, now=0.0)

        self.assertEqual([], actions)
        self.assertEqual([], self.room.tick(now=600.0))
        self.assertFalse(self.room.snapshot().alert_active)


    def test_open_window_and_unoccupied_starts_timer_without_immediate_alert(self) -> None:
        self.room.update_window(True, now=100.0)
        actions = self.room.update_occupancy(False, now=100.0)

        self.assertEqual([], actions)
        self.assertFalse(self.room.snapshot().alert_active)


    def test_alert_activates_after_five_minutes(self) -> None:
        self.room.update_window(True, now=100.0)
        self.room.update_occupancy(False, now=100.0)

        self.assertEqual([], self.room.tick(now=399.9))

        actions = self.room.tick(now=400.0)

        self.assertEqual(1, len(actions))
        self.assertTrue(actions[0].active)
        self.assertEqual("window_open_while_unoccupied", actions[0].reason,)
        self.assertTrue(self.room.snapshot().alert_active)


    def test_active_alert_is_not_emitted_repeatedly(self) -> None:
        self.room.update_window(True, now=0.0)
        self.room.update_occupancy(False, now=0.0)

        self.assertEqual(1, len(self.room.tick(now=300.0)))
        self.assertEqual([], self.room.tick(now=301.0))
        self.assertEqual([], self.room.tick(now=600.0))


    def test_recent_motion_keeps_room_in_use(self) -> None:
        self.room.update_motion(True, now=100.0)
        self.room.update_occupancy(False, now=110.0)

        self.assertTrue(self.room.snapshot().room_in_use)


    def test_motion_expiry_then_alert_delay(self) -> None:
        self.room.update_window(True, now=0.0)
        self.room.update_motion(True, now=0.0)
        self.room.update_occupancy(False, now=10.0)

        self.assertEqual([], self.room.tick(now=299.9))
        self.assertEqual([], self.room.tick(now=300.0))
        self.assertEqual([], self.room.tick(now=599.9))

        actions = self.room.tick(now=600.0)

        self.assertEqual(1, len(actions))
        self.assertTrue(actions[0].active)


    def test_motion_clears_alert(self):
        self.room.update_window(True, now=0.0)
        self.room.update_occupancy(False, now=0.0)

        actions = self.room.tick(now=300.0)

        self.assertEqual(1, len(actions))
        self.assertTrue(actions[0].active)

        actions = self.room.update_motion(True, now=301.0)

        self.assertEqual(1, len(actions))
        self.assertFalse(actions[0].active)
        self.assertTrue(self.room.snapshot().room_in_use)


    def test_occupancy_return_clears_alert(self) -> None:
        self.room.update_window(True, now=0.0)
        self.room.update_occupancy(False, now=0.0)
        self.room.tick(now=300.0)

        actions = self.room.update_occupancy(True, now=301.0)

        self.assertEqual(1, len(actions))
        self.assertFalse(actions[0].active)
        self.assertEqual("condition_cleared", actions[0].reason)
        self.assertFalse(self.room.snapshot().alert_active)


    def test_closing_window_clears_alert(self) -> None:
        self.room.update_window(True, now=0.0)
        self.room.update_occupancy(False, now=0.0)
        self.room.tick(now=300.0)

        actions = self.room.update_window(False, now=301.0)

        self.assertEqual(1, len(actions))
        self.assertFalse(actions[0].active)
        self.assertFalse(self.room.snapshot().alert_active)


    def test_timer_resets_when_condition_is_cleared(self) -> None:
        self.room.update_window(True, now=0.0)
        self.room.update_occupancy(False, now=0.0)

        self.room.update_occupancy(True, now=200.0)
        self.room.update_occupancy(False, now=250.0)

        self.assertEqual([], self.room.tick(now=549.9))
        self.assertEqual(1, len(self.room.tick(now=550.0)))


    def test_unknown_occupancy_never_starts_alert_timer(self) -> None:
        self.room.update_window(True, now=0.0)

        self.assertEqual([], self.room.tick(now=1000.0))
        self.assertFalse(self.room.snapshot().alert_active)


    def test_invalid_alert_delay_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            RoomController(room_id="111", alert_delay_seconds=0)


    # HVAC Unit Tests

    def test_hvac_waits_for_window_and_use_state(self) -> None:
        self.room.update_temperature(22.0)
        self.assertIsNone(self.room.evaluate_hvac())


    def test_normal_occupied_room_enters_auto(self) -> None:
        self.room.update_window(False, now=0.0)
        self.room.update_occupancy(True, now=0.0)
        self.room.update_temperature(22.0)
        self.room.update_co2(700.0)

        action = self.room.evaluate_hvac()

        self.assertEqual("auto", action.mode)
        self.assertEqual("normal_conditions", action.reason)


    def test_same_decision_is_not_reemitted(self) -> None:
        self.room.update_window(False, now=0.0)
        self.room.update_occupancy(True, now=0.0)

        self.assertIsNotNone(self.room.evaluate_hvac())
        self.assertIsNone(self.room.evaluate_hvac())


    def test_opening_window_changes_hvac_to_off(self) -> None:
        self.room.update_window(False, now=0.0)
        self.room.update_occupancy(True, now=0.0)
        self.room.evaluate_hvac()

        self.room.update_window(True, now=1.0)
        action = self.room.evaluate_hvac()

        self.assertEqual("off", action.mode)
        self.assertEqual("window_open", action.reason)


    def test_closing_window_allows_restart(self) -> None:
        self.room.update_occupancy(True, now=0.0)
        self.room.update_temperature(22.0)
        self.room.update_co2(700.0)

        self.room.update_window(True, now=0.0)
        self.room.evaluate_hvac()

        self.room.update_window(False, now=1.0)
        action = self.room.evaluate_hvac()

        self.assertEqual("auto", action.mode)


    def test_high_co2_requests_ventilation(self) -> None:
        self.room.update_window(False, now=0.0)
        self.room.update_occupancy(True, now=0.0)
        self.room.update_co2(1300.0)

        action = self.room.evaluate_hvac()

        self.assertEqual("ventilate", action.mode)

    def test_negative_co2_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.room.update_co2(-1.0)


if __name__ == "__main__":
    unittest.main()
