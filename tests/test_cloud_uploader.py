from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import Mock
from contextlib import closing
import httpx

from CSRC import topics
from services.cloud_uploader.azure_uploader import AzureUploader, RetryWorker
from services.cloud_uploader.data_adapter import CloudState, adapt_message, subscriptions
from services.cloud_uploader.sqlite_buffer import SQLiteBuffer


class CloudAdapterTests(unittest.TestCase):
    def test_sensor_mapping_and_contract(self):
        cases = [("window", True, "OPEN"), ("motion", False, False),
                 ("temperature", 23.5, 23.5), ("co2", 700.4, 700)]
        for sensor, value, expected in cases:
            with self.subTest(sensor=sensor):
                state, = adapt_message(topics.sensor_topic("111", sensor), {"value": value})
                self.assertEqual(state.topic, f"campus/rooms/111/sensors/{sensor}/state")
                self.assertEqual(state.value, expected)
                self.assertEqual(state.source_id, f"{sensor}-111")

    def test_only_supported_normal_room_topics(self):
        for topic in (topics.sensor_topic("222", "window"),
                      topics.sensor_topic("111", "occupancy"),
                      topics.sensor_topic("111", "power"),
                      "CSRC/lab/test/room/LAB-1/sensor/window"):
            self.assertEqual(adapt_message(topic, {"value": True}), [])
            self.assertNotIn(topic, subscriptions())

    def test_invalid_sensor_values(self):
        for sensor, value in (("window", 1), ("motion", "true"),
                              ("temperature", float("nan")), ("co2", -1)):
            with self.subTest(sensor=sensor):
                with self.assertRaises(ValueError):
                    adapt_message(topics.sensor_topic("111", sensor), {"value": value})

    def test_room_state_mapping_and_unknown_usage(self):
        topic = topics.room_state_topic("111")
        states = adapt_message(topic, {"room_id": "111", "room_in_use": False, "alert_active": True})
        self.assertEqual([s.value for s in states], [False, "ON"])
        self.assertEqual([s.value for s in adapt_message(topic, {"room_id": "111", "room_in_use": None, "alert_active": False})], ["OFF"])
        with self.assertRaises(ValueError):
            adapt_message(topic, {"room_id": "222", "alert_active": False})

    def test_hvac_mapping_preserves_existing_azure_contract(self):
        for mode in ("off", "auto", "heat", "cool", "ventilate"):
            state, = adapt_message(topics.hvac_command_topic("111"), {"mode": mode})
            self.assertEqual(state.value, "OFF" if mode == "off" else "ON")


class CloudBufferAndUploadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "mqtt_buffer.db"
        self.buffer = SQLiteBuffer(self.path)
        self.buffer.initialize()
        self.topic = topics.sensor_topic("111", "temperature")
        self.payload = '{"value": 23.5}'
        self.states = adapt_message(self.topic, json.loads(self.payload))

    def enqueue(self, retained=False):
        return self.buffer.enqueue(self.topic, self.payload, retained, self.states)

    def uploader(self, send):
        return AzureUploader(self.buffer, url="https://example.invalid/api/ingest", function_key="test-key", send=send)

    @staticmethod
    def receipt(message, status=201):
        return {"status": "stored", "persisted": True, "event_id": message["event_id"],
                "room_id": "111", "topic": message["topic"],
                "event_created": status == 201, "state_updated": True}

    def test_persistent_buffer_sequences_and_retained_replay(self):
        self.assertEqual(self.enqueue(True), 1)
        other = SQLiteBuffer(self.path)
        other.initialize()
        self.assertEqual(other.enqueue(self.topic, self.payload, True, self.states), 0)
        self.assertEqual(other.enqueue(self.topic, self.payload, False, self.states), 1)
        messages = other.pending()
        self.assertEqual([m["envelope"]["payload"]["sequence"] for m in messages], [1, 2])
        self.assertNotEqual(messages[0]["event_id"], messages[1]["event_id"])
        self.assertTrue(messages[0]["envelope"]["mqtt_retained"])
        self.assertFalse(messages[1]["envelope"]["mqtt_retained"])

    def test_multi_event_failure_rolls_back_sequences_and_outbox(self):
        with self.assertRaises(ValueError):
            self.buffer.enqueue(self.topic, self.payload, False,
                                [self.states[0], CloudState("invalid", "invalid", float("nan"))])
        self.assertEqual(self.buffer.pending(), [])
        self.enqueue()
        self.assertEqual(self.buffer.pending()[0]["envelope"]["payload"]["sequence"], 1)

    def test_valid_receipt_confirms_delivery(self):
        self.enqueue()
        message, = self.buffer.pending()
        send = Mock(return_value=httpx.Response(201, json=self.receipt(message)))
        self.assertEqual(self.uploader(send).upload(message), "delivered")
        self.assertEqual(self.buffer.pending(), [])
        self.assertEqual(send.call_args.kwargs["json"], message["envelope"])
        self.assertEqual(send.call_args.kwargs["headers"]["x-functions-key"], "test-key")
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT status, attempts FROM outgoing_messages").fetchone(), ("delivered", 1))

    def test_retries_reuse_event_id_and_sequence(self):
        self.enqueue()
        message, = self.buffer.pending()
        send = Mock(side_effect=[httpx.ConnectError("offline"), httpx.Response(200, json=self.receipt(message, 200))])
        uploader = self.uploader(send)
        self.assertEqual(uploader.upload(message), "retry")
        pending, = self.buffer.pending()
        self.assertEqual(pending["attempts"], 1)
        self.assertEqual(pending["envelope"], message["envelope"])
        self.assertEqual(uploader.upload(pending), "delivered")
        self.assertEqual(self.buffer.pending(), [])

    def test_invalid_confirmation_stays_pending(self):
        self.enqueue()
        message, = self.buffer.pending()
        receipt = self.receipt(message)
        receipt["event_id"] = "wrong"
        uploader = self.uploader(Mock(return_value=httpx.Response(201, json=receipt)))
        self.assertEqual(uploader.upload(message), "retry")
        self.assertEqual(len(self.buffer.pending()), 1)

    def test_http_failure_classification(self):
        self.enqueue()
        message, = self.buffer.pending()
        for code, expected in ((401, "authentication"), (429, "retry"), (503, "retry"), (400, "blocked")):
            with self.subTest(code=code):
                uploader = self.uploader(Mock(return_value=httpx.Response(code)))
                self.assertEqual(uploader.upload(message), expected)
        self.assertEqual(self.buffer.pending(), [])
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT status, attempts FROM outgoing_messages").fetchone(), ("blocked", 4))

    def test_retry_worker_backoff_and_shutdown(self):
        self.enqueue()
        message, = self.buffer.pending()
        send = Mock(side_effect=[httpx.Response(503), httpx.Response(503), httpx.Response(201, json=self.receipt(message))])
        stop = Event()
        now = [0.0]
        worker = RetryWorker(self.buffer, self.uploader(send), stop, clock=lambda: now[0])
        worker.tick()
        now[0] = 4
        worker.tick()
        self.assertEqual(send.call_count, 1)
        now[0] = 5
        worker.tick()
        now[0] = 14
        worker.tick()
        self.assertEqual(send.call_count, 2)
        now[0] = 15
        worker.tick()
        self.assertEqual(send.call_count, 3)
        self.assertEqual(self.buffer.pending(), [])
        stop.set()
        self.enqueue()
        worker.tick()
        self.assertEqual(send.call_count, 3)

    def test_missing_credentials_rejected(self):
        with self.assertRaises(ValueError):
            AzureUploader(self.buffer, url="https://example.invalid", function_key="")
        with self.assertRaises(ValueError):
            AzureUploader(self.buffer, url="http://example.invalid", function_key="test-key")


if __name__ == "__main__":
    unittest.main()
