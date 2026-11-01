from __future__ import annotations

import unittest

from services.dashboard.digital_twin import RoomTwin
from services.dashboard.digital_twin_store import DigitalTwinStore


def twin(room_id: str, *, temperature_c: float = 22.0) -> RoomTwin:
    return RoomTwin(
        room_id=room_id,
        window_open=False,
        occupied=True,
        motion_detected=False,
        temperature_c=temperature_c,
        co2_ppm=700.0,
        room_in_use=True,
        alert_active=False,
        hvac_mode="auto",
        hvac_reason="normal_conditions",
    )


class DigitalTwinStoreTests(unittest.TestCase):
    def test_new_room_is_added(self) -> None:
        store = DigitalTwinStore()
        store.update(twin("111"))
        self.assertEqual("111", store.get("111").room_id)


    def test_existing_room_is_replaced(self) -> None:
        store = DigitalTwinStore()
        store.update(twin("111", temperature_c=20.0))
        store.update(twin("111", temperature_c=25.0))
        self.assertEqual(25.0, store.get("111").temperature_c)


    def test_get_all_is_sorted_and_snapshot_based(self) -> None:
        store = DigitalTwinStore()
        store.update(twin("222"))
        store.update(twin("111"))
        result = store.get_all()
        self.assertIsInstance(result, tuple)
        self.assertEqual(["111", "222"], [room.room_id for room in result])


if __name__ == "__main__":
    unittest.main()
