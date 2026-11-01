from __future__ import annotations

import unittest

from services.dashboard.digital_twin import RoomTwin


class RoomTwinTests(unittest.TestCase):
    def valid_payload(self):
        return {
            "room_id": "111",
            "window_open": False,
            "occupied": True,
            "motion_detected": False,
            "temperature_c": 22.5,
            "co2_ppm": 750,
            "room_in_use": True,
            "alert_active": False,
            "hvac_mode": "auto",
            "hvac_reason": "normal_conditions",
        }


    def test_valid_payload_creates_twin(self) -> None:
        twin = RoomTwin.from_payload("111", self.valid_payload())
        self.assertEqual("111", twin.room_id)
        self.assertEqual(22.5, twin.temperature_c)
        self.assertTrue(twin.room_in_use)


    def test_unknown_values_are_preserved(self) -> None:
        payload = self.valid_payload()
        payload["temperature_c"] = None
        payload["room_in_use"] = None
        twin = RoomTwin.from_payload("111", payload)
        self.assertIsNone(twin.temperature_c)
        self.assertIsNone(twin.room_in_use)


    def test_mismatched_room_id_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            RoomTwin.from_payload(
                "111",
                {**self.valid_payload(), "room_id": "222"},
            )


    def test_invalid_numeric_boolean_is_rejected(self) -> None:
        payload = self.valid_payload()
        payload["temperature_c"] = True
        with self.assertRaises(ValueError):
            RoomTwin.from_payload("111", payload)


if __name__ == "__main__":
    unittest.main()
