from __future__ import annotations

import unittest

from services.dashboard.digital_twin import RoomTwin
from services.dashboard.digital_twin_store import DigitalTwinStore
from services.dashboard.web_app import create_app


class DashboardWebAppTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = DigitalTwinStore()
        self.app = create_app(self.store)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()


    def test_index_returns_dashboard(self) -> None:
        response = self.client.get("/")
        self.assertEqual(200, response.status_code)
        self.assertIn(b"Digital Twin Dashboard", response.data)


    def test_empty_room_api_returns_empty_list(self) -> None:
        response = self.client.get("/api/rooms")
        self.assertEqual(200, response.status_code)
        self.assertEqual([], response.get_json())


    def test_room_api_returns_current_twin(self) -> None:
        self.store.update(
            RoomTwin(
                room_id="111",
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
        response = self.client.get("/api/rooms")
        rooms = response.get_json()
        self.assertEqual(200, response.status_code)
        self.assertEqual(1, len(rooms))
        self.assertEqual("111", rooms[0]["room_id"])


    def test_health(self) -> None:
        response = self.client.get("/health")
        self.assertEqual(200, response.status_code)
        self.assertEqual({"status": "ok"}, response.get_json())


if __name__ == "__main__":
    unittest.main()
