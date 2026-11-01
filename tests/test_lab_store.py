from __future__ import annotations

import unittest

from CSRC.lab.lab_config import LabConfig
from services.dashboard.digital_twin import RoomTwin
from services.dashboard.lab_store import LabEvent, LabStore


class LabStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = LabStore()
        self.store.create("abc123", "LAB-1", LabConfig())


    def test_state_and_events_are_exposed_in_snapshot(self) -> None:
        self.store.update_twin(
            "abc123",
            RoomTwin(
                room_id="LAB-1",
                window_open=False,
                occupied=True,
                motion_detected=False,
                temperature_c=22.0,
                co2_ppm=700.0,
                room_in_use=True,
                alert_active=False,
                hvac_mode="auto",
                hvac_reason="normal_conditions",
            )
        )
        self.store.add_event(
            "abc123",
            LabEvent(
                timestamp=100.0,
                type="sensor",
                message="Window → CLOSED",
            )
        )

        snapshot = self.store.snapshot("abc123")

        self.assertEqual("LAB-1", snapshot["room_id"])
        self.assertEqual("auto", snapshot["room"]["hvac_mode"])
        self.assertEqual(1, len(snapshot["events"]))


    def test_scenario_metadata_updates_from_event(self) -> None:
        self.store.add_event(
            "abc123",
            LabEvent(
                timestamp=100.0,
                type="scenario",
                message="started",
                metadata={
                    "scenario_running": True,
                    "scenario_name": "hvac_demo",
                }
            )
        )

        snapshot = self.store.snapshot("abc123")

        self.assertTrue(snapshot["scenario"]["running"])
        self.assertEqual("hvac_demo", snapshot["scenario"]["name"])


    def test_event_history_is_bounded(self) -> None:
        for index in range(self.store.MAX_EVENTS + 10):
            self.store.add_event(
                "abc123",
                LabEvent(
                    timestamp=float(index),
                    type="event",
                    message=str(index),
                )
            )

        snapshot = self.store.snapshot("abc123")
        self.assertEqual(self.store.MAX_EVENTS, len(snapshot["events"]))


if __name__ == "__main__":
    unittest.main()
