from __future__ import annotations

import unittest

from CSRC.notification.notification_topics import production_notification_topic, lab_notification_topic, notification_subscriptions, parse_notification_topic
from services.notification.notification_request import NotificationRequest


class NotificationTopicsAndRequestTests(unittest.TestCase):
    def payload(self, **extra):
        return dict(event_id="a" * 32, room_id="111", notification_type="window_left_open", reason="window_open_while_unoccupied", lab=False, **extra)


    def test_prod_topic(self):
        text = production_notification_topic("111")
        parsed = parse_notification_topic(text)

        self.assertFalse(parsed.lab)
        self.assertEqual("111", parsed.room_id)


    def test_lab_topic(self):
        text = lab_notification_topic("abcd1234", "LAB-1")
        parsed = parse_notification_topic(text)

        self.assertTrue(parsed.lab)
        self.assertEqual("abcd1234", parsed.session_id)


    def test_bad_topics_ignored(self):
        for text in ("CSRC/room/111/state", "CSRC/room/111/command/alert", "CSRC/lab/x/room/y/sensor/window", "CSRC/room/+/notification/request"):
            self.assertIsNone(parse_notification_topic(text))


    def test_subscriptions_cover_both(self):
        self.assertEqual(2, len(notification_subscriptions()))


    def test_parse_valid_production_request(self):
        topic = parse_notification_topic(production_notification_topic("111"))
        request = NotificationRequest.from_payload(topic, self.payload())

        self.assertFalse(request.lab)


    def test_reject_room_mismatch(self):
        topic = parse_notification_topic(production_notification_topic("222"))

        with self.assertRaises(ValueError):
            NotificationRequest.from_payload(topic, self.payload())


    def test_reject_lab_without_test_flag(self):
        topic = parse_notification_topic(lab_notification_topic("abcd1234", "LAB-1"))
        payload = self.payload()
        payload.update(room_id="LAB-1", lab=True, session_id="abcd1234")

        with self.assertRaises(ValueError):
            NotificationRequest.from_payload(topic, payload)

        payload["test"] = True

        self.assertTrue(NotificationRequest.from_payload(topic, payload).lab)


    def test_reject_unsafe_room_id_for_mail_header(self):
        topic = parse_notification_topic(production_notification_topic("bad\nInjected"))

        with self.assertRaises(ValueError):
            NotificationRequest.from_payload(topic, {**self.payload(), "room_id": "bad\nInjected"})


if __name__ == "__main__":
    unittest.main()
