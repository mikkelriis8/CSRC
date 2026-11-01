from __future__ import annotations

import unittest

from CSRC import topics
from CSRC.lab import lab_topics


class LabTopicsTests(unittest.TestCase):
    def test_lab_sensor_topic_and_parser(self) -> None:
        topic = lab_topics.lab_sensor_topic("abc123", "LAB-1", "window")

        self.assertEqual("CSRC/lab/abc123/room/LAB-1/sensor/window", topic)

        parsed = lab_topics.parse_lab_sensor_topic(topic)
        self.assertEqual("abc123", parsed.session_id)
        self.assertEqual("LAB-1", parsed.room_id)
        self.assertEqual("window", parsed.sensor)


    def test_lab_state_topic_and_parser(self) -> None:
        topic = lab_topics.lab_state_topic("abc123", "LAB-1")

        parsed = lab_topics.parse_lab_state_topic(topic)

        self.assertEqual("abc123", parsed.session_id)
        self.assertEqual("LAB-1", parsed.room_id)


    def test_lab_topics_are_outside_production_room_namespace(self) -> None:
        self.assertTrue(lab_topics.lab_sensor_subscription().startswith("CSRC/lab/"))
        self.assertNotIn("CSRC/room/", lab_topics.lab_sensor_subscription())
        self.assertIsNone(topics.parse_sensor_topic(lab_topics.lab_sensor_topic("abc123", "LAB-1", "window")))


    def test_invalid_wildcard_session_id_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            lab_topics.lab_event_topic("+")


if __name__ == "__main__":
    unittest.main()
