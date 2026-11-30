from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from CSRC.mqtt_client import MQTTMessageHandler
from CSRC.notification.notification_topics import lab_notification_topic, production_notification_topic
from services.lab_controller.lab_controller import LabController
from services.logic_controller.logic_controller import LogicController


class FakeMQTT:
    def __init__(self, **kwargs):
        self.messages = []
        self.callback = kwargs["on_message_clbk"]
        self.topics = kwargs.get("topics")

    def connect(self):
        pass

    def disconnect(self):
        pass

    def publish(self, topic, payload, *, qos=0, retain=False):
        self.messages.append((topic, payload, qos, retain))


class FakeScheduler:
    def __init__(self, **kwargs):
        self.callback = kwargs["callback"]

    def start(self):
        pass

    def stop(self):
        pass


class NotificationDispatchTests(unittest.TestCase):
    @patch("services.lab_controller.lab_controller.Scheduler", FakeScheduler)
    @patch("services.lab_controller.lab_controller.MQTTClient", FakeMQTT)
    def test_lab_scheduled_escalation_publishes_without_snapshot_change(self):
        lab = LabController()
        session_id = "abcd1234"
        lab._LabController__mqtt_event_received(MQTTMessageHandler(
            f"CSRC/lab/{session_id}/control/create",
            json.dumps({"config": {"alert_delay_seconds": 1, "notification_delay_seconds": 1, "enable_test_notifications": True}}),
        ))

        session = lab._LabController__sessions[session_id]
        session.apply_sensor("window", True, now=-100)
        session.apply_sensor("occupancy", False, now=-100)
        session.tick(now=-99)

        mqtt = lab._LabController__mqtt_client
        mqtt.messages.clear()
        lab._LabController__evaluate_sessions()
        expected = lab_notification_topic(session_id, "LAB-1")
        notification = [m for m in mqtt.messages if m[0] == expected]

        self.assertEqual(1, len(notification))
        self.assertTrue(notification[0][1]["test"])
        self.assertFalse(notification[0][3])
        self.assertTrue(all(not topic.startswith("CSRC/room/") for topic, *_ in mqtt.messages))

        lab._LabController__evaluate_sessions()

        self.assertEqual(1, len([m for m in mqtt.messages if m[0] == expected]))


    @patch("services.lab_controller.lab_controller.Scheduler", FakeScheduler)
    @patch("services.lab_controller.lab_controller.MQTTClient", FakeMQTT)
    def test_lab_does_not_publish_when_session_disabled(self):
        lab = LabController()
        session_id = "abcd1234"
        lab._LabController__mqtt_event_received(MQTTMessageHandler(
            f"CSRC/lab/{session_id}/control/create",
            json.dumps({"config": {"alert_delay_seconds": 1, "notification_delay_seconds": 1}}),
        ))
        session = lab._LabController__sessions[session_id]
        session.apply_sensor("window", True, now=-100)
        session.apply_sensor("occupancy", False, now=-100)
        session.tick(now=-99)
        lab._LabController__evaluate_sessions()
        expected = lab_notification_topic(session_id, "LAB-1")
        self.assertFalse(any(topic == expected for topic, *_ in lab._LabController__mqtt_client.messages))


    @patch("services.logic_controller.logic_controller.Scheduler", FakeScheduler)
    @patch("services.logic_controller.logic_controller.MQTTClient", FakeMQTT)
    def test_production_scheduled_escalation_publishes_once(self):
        logic = LogicController(alert_delay_seconds=1, notification_delay_seconds=1)
        room = logic._LogicController__room_manager.get_or_create("111")

        room.update_window(True, now=-100)
        room.update_occupancy(False, now=-100)

        room.tick(now=-99)

        logic._LogicController__evaluate_rooms()
        mqtt = logic._LogicController__mqtt_client
        topic = production_notification_topic("111")
        messages = [m for m in mqtt.messages if m[0] == topic]

        self.assertEqual(1, len(messages))
        self.assertFalse(messages[0][3])
        self.assertFalse(messages[0][1]["lab"])

        logic._LogicController__evaluate_rooms()

        self.assertEqual(1, len([m for m in mqtt.messages if m[0] == topic]))


    @patch("services.logic_controller.logic_controller.Scheduler", FakeScheduler)
    @patch("services.logic_controller.logic_controller.MQTTClient", FakeMQTT)
    def test_power_state_and_light_actuator_command(self):
        logic = LogicController()
        mqtt = logic._LogicController__mqtt_client

        logic._LogicController__mqtt_event_received(MQTTMessageHandler(
            "CSRC/room/111/sensor/power", json.dumps({"value": 1300}),
        ))
        state = [m for m in mqtt.messages if m[0] == "CSRC/room/111/state"][-1]
        self.assertEqual(1300, state[1]["power_w"])
        self.assertEqual("high", state[1]["power_mode"])
        self.assertFalse(any(m[0].endswith("/command/alert") for m in mqtt.messages))

        logic._LogicController__mqtt_event_received(MQTTMessageHandler(
            "CSRC/room/111/sensor/motion", json.dumps({"value": True}),
        ))
        light_topic = "CSRC/room/111/command/light"
        light_on = [m for m in mqtt.messages if m[0] == light_topic]
        self.assertEqual(1, len(light_on))
        self.assertEqual({"on": True, "reason": "motion_detected"}, light_on[0][1])
        self.assertTrue(light_on[0][3])

        room = logic._LogicController__room_manager.get_or_create("111")
        room.update_motion(True, now=-1000)
        logic._LogicController__evaluate_rooms()
        lights = [m for m in mqtt.messages if m[0] == light_topic]
        self.assertEqual(2, len(lights))
        self.assertFalse(lights[-1][1]["on"])
        logic._LogicController__evaluate_rooms()
        self.assertEqual(2, len([m for m in mqtt.messages if m[0] == light_topic]))


    @patch("services.lab_controller.lab_controller.Scheduler", FakeScheduler)
    @patch("services.lab_controller.lab_controller.MQTTClient", FakeMQTT)
    def test_lab_power_and_light_remain_isolated(self):
        lab = LabController()
        session_id = "abcd1234"
        lab._LabController__mqtt_event_received(MQTTMessageHandler(
            f"CSRC/lab/{session_id}/control/create",
            json.dumps({"config": {"light_delay_seconds": 2, "power_threshold_w": 500}}),
        ))
        mqtt = lab._LabController__mqtt_client
        mqtt.messages.clear()

        for sensor, value in (("power", 800), ("motion", True)):
            lab._LabController__mqtt_event_received(MQTTMessageHandler(
                f"CSRC/lab/{session_id}/room/LAB-1/sensor/{sensor}",
                json.dumps({"value": value}),
            ))

        commands = [m for m in mqtt.messages if m[0].endswith("/command/light")]
        self.assertEqual(1, len(commands))
        self.assertTrue(commands[0][1]["on"])
        self.assertFalse(commands[0][3])
        self.assertTrue(any(m[1].get("type") == "power" for m in mqtt.messages if m[0].endswith("/event")))
        self.assertFalse(any(m[0].startswith("CSRC/room/") for m in mqtt.messages))

        session = lab._LabController__sessions[session_id]
        session._LabSession__room.update_motion(True, now=-1000)
        lab._LabController__evaluate_sessions()
        commands = [m for m in mqtt.messages if m[0].endswith("/command/light")]
        self.assertEqual(2, len(commands))
        self.assertFalse(commands[-1][1]["on"])


if __name__ == "__main__":
    unittest.main()
