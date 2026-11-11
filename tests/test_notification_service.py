from __future__ import annotations

import json
import smtplib
import threading
import unittest
from unittest.mock import MagicMock, patch

from CSRC.mqtt_client import MQTTMessageHandler
from CSRC.notification.notification_topics import production_notification_topic, lab_notification_topic
from services.notification.notification_service import NotificationService
from services.notification.notification_request import NotificationRequest


def msg(topic, payload):
    return MQTTMessageHandler(topic=topic, payload=json.dumps(payload))


def payload(room_id="111", **extras):
    result = {
        "event_id": "c" * 32,
        "room_id": room_id,
        "notification_type": "window_left_open",
        "reason": "window_open_while_unoccupied",
        "lab": False,
    }
    result.update(extras)
    return result


class NotificationServiceTests(unittest.TestCase):
    @patch("services.notification.notification_service.MQTTClient")
    def test_deduplicates_queued_production_requests(self, mqtt):
        sender = MagicMock()
        service = NotificationService(mailer=sender, lab_tests_enabled=False)
        message = msg(production_notification_topic("111"), payload())
        service._NotificationService__on_message(message)
        service._NotificationService__on_message(message)
        self.assertEqual(1, service._NotificationService__queue.qsize())


    @patch("services.notification.notification_service.MQTTClient")
    def test_lab_request_is_blocked_by_default(self, mqtt):
        service = NotificationService(mailer=MagicMock(), lab_tests_enabled=False)
        message = msg(lab_notification_topic("1a2b3c4d", "LAB-1"), payload("LAB-1", lab=True, test=True, session_id="1a2b3c4d"))
        service._NotificationService__on_message(message)
        self.assertTrue(service._NotificationService__queue.empty())


    @patch("services.notification.notification_service.MQTTClient")
    def test_lab_request_is_accepted_when_service_opted_in(self, mqtt):
        service = NotificationService(mailer=MagicMock(), lab_tests_enabled=True)
        message = msg(lab_notification_topic("1a2b3c4d", "LAB-1"), payload("LAB-1", lab=True, test=True, session_id="1a2b3c4d"))
        service._NotificationService__on_message(message)
        self.assertEqual(1, service._NotificationService__queue.qsize())


    @patch("services.notification.notification_service.MQTTClient")
    def test_invalid_payload_does_not_enqueue(self, mqtt):
        service = NotificationService(mailer=MagicMock(), lab_tests_enabled=True)
        service._NotificationService__on_message(msg(production_notification_topic("111"), {"garbage": 3}))
        self.assertTrue(service._NotificationService__queue.empty())


    @patch("services.notification.notification_service.MQTTClient")
    def test_retries_temporary_smtp_failure_then_succeeds(self, mqtt):
        mailer = MagicMock()
        mailer.deliver.side_effect = [smtplib.SMTPServerDisconnected("unavailable"), None]
        service = NotificationService(mailer=mailer, retry_delay_seconds=0)
        request = NotificationRequest("a" * 32, "111", "window_left_open", "window_open_while_unoccupied")
        service._NotificationService__deliver_with_retries(request)
        self.assertEqual(2, mailer.deliver.call_count)


    @patch("services.notification.notification_service.MQTTClient")
    def test_valid_request_reaches_worker(self, mqtt):
        delivered = threading.Event()
        mailer = MagicMock()
        mailer.deliver.side_effect = lambda req: delivered.set()
        service = NotificationService(mailer=mailer)

        try:
            service.start()
            service._NotificationService__on_message(msg(production_notification_topic("111"), payload()))
            self.assertTrue(delivered.wait(1))
        finally:
            service.stop()

        mailer.deliver.assert_called_once()


if __name__ == "__main__":
    unittest.main()
