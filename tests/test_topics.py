from __future__ import annotations

import unittest

from CSRC import topics


class TopicsTests(unittest.TestCase):
    def test_parse_window_sensor_topic(self):
        parsed = topics.parse_sensor_topic("CSRC/room/111/sensor/window")

        self.assertIsNotNone(parsed)
        self.assertEqual("111", parsed.room_id)
        self.assertEqual(topics.WINDOW_SENSOR, parsed.sensor)


    def test_parse_occupancy_sensor_topic(self):
        parsed = topics.parse_sensor_topic("CSRC/room/222/sensor/occupancy")

        self.assertIsNotNone(parsed)
        self.assertEqual("222", parsed.room_id)
        self.assertEqual(topics.OCCUPANCY_SENSOR, parsed.sensor)


    def test_parse_motion_sensor_topic(self):
        parsed = topics.parse_sensor_topic("CSRC/room/333/sensor/motion")

        self.assertIsNotNone(parsed)
        self.assertEqual("333", parsed.room_id)
        self.assertEqual(topics.MOTION_SENSOR, parsed.sensor)

    def test_parse_light_sensor_topic(self):
        parsed = topics.parse_sensor_topic("CSRC/room/777/sensor/light")

        self.assertIsNotNone(parsed)
        self.assertEqual("777", parsed.room_id)
        self.assertEqual(topics.LIGHT_SENSOR, parsed.sensor)


    def test_parse_temperature_sensor_topic(self):
        parsed = topics.parse_sensor_topic("CSRC/room/444/sensor/temperature")

        self.assertIsNotNone(parsed)
        self.assertEqual("444", parsed.room_id)
        self.assertEqual(topics.TEMPERATURE_SENSOR, parsed.sensor)


    def test_parse_co2_sensor_topic(self):
        parsed = topics.parse_sensor_topic("CSRC/room/555/sensor/co2")

        self.assertIsNotNone(parsed)
        self.assertEqual("555", parsed.room_id)
        self.assertEqual(topics.CO2_SENSOR, parsed.sensor)

    def test_parse_power_sensor_topic(self):
        parsed = topics.parse_sensor_topic("CSRC/room/666/sensor/power")

        self.assertIsNotNone(parsed)
        self.assertEqual("666", parsed.room_id)
        self.assertEqual(topics.POWER_SENSOR, parsed.sensor)


    def test_room_state_subscription(self):
        self.assertEqual("CSRC/room/+/state", topics.room_state_subscription())


    def test_parse_room_state_topic(self):
        self.assertEqual("111", topics.parse_room_state_topic("CSRC/room/111/state"),)


    def test_invalid_room_state_topic_is_rejected(self):
        self.assertIsNone(topics.parse_room_state_topic("CSRC/room/111/sensor/window"))


    def test_unknown_sensor_is_rejected(self):
        self.assertIsNone(topics.parse_sensor_topic("CSRC/room/111/sensor/unknown"))


    def test_unrelated_topic_is_rejected(self):
        self.assertIsNone(topics.parse_sensor_topic("CSRC/test"))


    def test_output_topics(self):
        self.assertEqual("CSRC/room/111/state", topics.room_state_topic("111"))
        self.assertEqual("CSRC/room/222/command/alert", topics.alert_command_topic("222"))
        self.assertEqual("CSRC/room/333/sensor/motion", topics.sensor_topic("333", topics.MOTION_SENSOR))
        self.assertEqual("CSRC/room/444/command/hvac", topics.hvac_command_topic("444"))


if __name__ == "__main__":
    unittest.main()
