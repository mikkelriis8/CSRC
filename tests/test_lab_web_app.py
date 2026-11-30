from __future__ import annotations

import unittest

from CSRC.lab.lab_config import LabConfig
from services.dashboard.digital_twin_store import DigitalTwinStore
from services.dashboard.lab_store import LabStore
from services.dashboard.web_app import create_app


class FakeLabService:
    def __init__(self, store: LabStore) -> None:
        self.store = store
        self.last_sensor = None
        self.last_scenario = None


    def create_session(self, config: LabConfig) -> str:
        self.store.create("test1234", "LAB-1", config)
        return "test1234"


    def delete_session(self, session_id: str) -> None:
        if not self.store.exists(session_id):
            raise KeyError("Lab session does not exist")
        self.store.remove(session_id)


    def reset_session(self, session_id: str, config: LabConfig) -> None:
        if not self.store.exists(session_id):
            raise KeyError("Lab session does not exist")


    def send_sensor(self, session_id: str, sensor: str, value) -> None:
        if not self.store.exists(session_id):
            raise KeyError("Lab session does not exist")
        self.last_sensor = (sensor, value)


    def start_scenario(self, session_id: str, name: str, *, step_delay_seconds: float, return_delay_seconds: float) -> None:
        self.last_scenario = name


    def stop_scenario(self, session_id: str) -> None:
        self.last_scenario = None


class LabWebAppTests(unittest.TestCase):
    def setUp(self) -> None:
        self.lab_store = LabStore()
        self.lab_service = FakeLabService(self.lab_store)
        self.app = create_app(DigitalTwinStore(), lab_store=self.lab_store, lab_service=self.lab_service)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()


    def test_lab_page(self) -> None:
        response = self.client.get("/lab")
        self.assertEqual(200, response.status_code)
        self.assertIn(b"Integration Test Lab", response.data)


    def test_create_and_get_session(self) -> None:
        created = self.client.post(
            "/api/lab/sessions",
            json={
                "config": {
                    "alert_delay_seconds": 2,
                    "motion_hold_seconds": 3,
                }
            }
        )

        self.assertEqual(201, created.status_code)
        session_id = created.get_json()["session_id"]

        response = self.client.get(f"/api/lab/sessions/{session_id}")
        self.assertEqual(200, response.status_code)
        self.assertEqual("LAB-1", response.get_json()["room_id"])


    def test_power_controls_and_lab_page_are_available(self) -> None:
        response = self.client.get("/lab")
        self.assertEqual(200, response.status_code)
        self.assertIn(b"power-input", response.data)
        self.assertIn(b"active-light-delay", response.data)
        self.assertIn(b"lamp-visual", response.data)

        self.lab_service.create_session(LabConfig())
        sent = self.client.post("/api/lab/sessions/test1234/sensor", json={"sensor": "power", "value": 1400})
        self.assertEqual(200, sent.status_code)
        self.assertEqual(("power", 1400), self.lab_service.last_sensor)


    def test_manual_sensor_route(self) -> None:
        self.lab_service.create_session(LabConfig())

        response = self.client.post(
            "/api/lab/sessions/test1234/sensor",
            json={
                "sensor": "window",
                "value": True
            }
        )

        self.assertEqual(200, response.status_code)
        self.assertEqual(("window", True), self.lab_service.last_sensor)


if __name__ == "__main__":
    unittest.main()
