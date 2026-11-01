from __future__ import annotations

import unittest

from CSRC.room.room_manager import RoomManager


class RoomManagerTests(unittest.TestCase):
    def test_get_or_create_returns_same_room_for_same_id(self) -> None:
        manager = RoomManager()

        first = manager.get_or_create("111")
        second = manager.get_or_create("111")

        self.assertIs(first, second)


    def test_different_ids_create_different_rooms(self) -> None:
        manager = RoomManager()

        room_111 = manager.get_or_create("111")
        room_222 = manager.get_or_create("222")

        self.assertIsNot(room_111, room_222)
        self.assertEqual("111", room_111.room_id)
        self.assertEqual("222", room_222.room_id)


    def test_get_all_returns_snapshot_of_known_rooms(self) -> None:
        manager = RoomManager()

        manager.get_or_create("111")
        first_snapshot = manager.get_all()

        manager.get_or_create("222")
        second_snapshot = manager.get_all()

        self.assertEqual(1, len(first_snapshot))
        self.assertEqual(2, len(second_snapshot))
        self.assertEqual({"111", "222"}, {room.room_id for room in second_snapshot})


    def test_manager_applies_alert_delay_to_created_rooms(self) -> None:
        manager = RoomManager(alert_delay_seconds=10.0)
        room = manager.get_or_create("111")

        room.update_window(True, now=0.0)
        room.update_occupancy(False, now=0.0)

        self.assertEqual([], room.tick(now=9.9))
        actions = room.tick(now=10.0)

        self.assertEqual(1, len(actions))
        self.assertTrue(actions[0].active)


    def test_motion_hold_propagates(self) -> None:
        manager = RoomManager(alert_delay_seconds=300.0, motion_hold_seconds=10.0)
        room = manager.get_or_create("111")
        
        room.update_motion(True, now=0.0)
        room.update_occupancy(False, now=0.0)
        
        room.tick(now=9.9)
        self.assertTrue(room.snapshot().room_in_use)
        
        room.tick(now=10.0)
        self.assertFalse(room.snapshot().room_in_use)


    def test_empty_room_id_is_rejected(self) -> None:
        manager = RoomManager()

        with self.assertRaises(ValueError):
            manager.get_or_create("")


    def test_invalid_alert_delay_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            RoomManager(alert_delay_seconds=0)


if __name__ == "__main__":
    unittest.main()
