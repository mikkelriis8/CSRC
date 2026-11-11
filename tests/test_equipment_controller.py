from __future__ import annotations

import unittest

from CSRC.room.room_state import RoomState
from CSRC.equipment.equipment_logic import EquipmentLogic

class EquipmentLogicTests(unittest.TestCase):

    def setUp(self) -> None:
        self.state = RoomState(room_id="111")
        self.equipment = EquipmentLogic(
            state=self.state,
            light_delay_seconds=300.0
        )

    def test_motion_turns_light_on(self) -> None:
        self.equipment.update_light(True, now=100.0)
        self.assertTrue(self.state.light)

    def test_light_stays_on_before_timeout(self) -> None:
        self.equipment.update_light(True, now=100.0)
        self.equipment.tick(now=399.9)
        self.assertTrue(self.state.light)

    def test_light_turns_off_after_timeout(self) -> None:
        self.equipment.update_light(True, now=100.0)
        self.equipment.tick(now=400.0)
        self.assertFalse(self.state.light)

    def test_new_motion_resets_timeout(self) -> None:
        self.equipment.update_light(True, now=100.0)
        self.equipment.update_light(True, now=200.0)

        self.equipment.tick(now=400.0)
        self.assertTrue(self.state.light)

        self.equipment.tick(now=500.0)
        self.assertFalse(self.state.light)

if __name__ == "__main__":
    unittest.main()