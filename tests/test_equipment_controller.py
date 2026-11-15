from __future__ import annotations

import unittest

from CSRC.equipment.equipment_logic import EquipmentLogic
from CSRC.room.room_state import RoomState


class EquipmentLogicTests(unittest.TestCase):
    def setUp(self):
        self.state = RoomState("111")
        self.equipment = EquipmentLogic(self.state, light_delay_seconds=5)


    def test_unknown_until_first_motion(self):
        self.equipment.tick(now=10)
        self.assertIsNone(self.state.light_on)


    def test_motion_turns_on_and_times_out(self):
        self.equipment.update_motion(True, now=10)
        self.assertTrue(self.state.light_on)
        self.equipment.update_motion(False, now=11)
        self.equipment.tick(now=14.9)
        self.assertTrue(self.state.light_on)
        self.equipment.tick(now=15)
        self.assertFalse(self.state.light_on)


    def test_new_motion_resets_deadline(self):
        self.equipment.update_motion(True, now=10)
        self.equipment.update_motion(True, now=13)
        self.equipment.tick(now=15)
        self.assertTrue(self.state.light_on)
        self.equipment.tick(now=18)
        self.assertFalse(self.state.light_on)


    def test_invalid_delay(self):
        for delay in (0, -2, float("nan"), True):
            with self.subTest(delay=delay), self.assertRaises(ValueError):
                EquipmentLogic(self.state, delay)


if __name__ == "__main__":
    unittest.main()
