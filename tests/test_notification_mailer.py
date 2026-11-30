from __future__ import annotations

import unittest
from unittest.mock import patch

from services.notification.mailer import SMTPMailer
from services.notification.notification_request import NotificationRequest


class NotificationMailerTests(unittest.TestCase):
    def setUp(self):
        self.mailer = SMTPMailer(host="mailpit", port=1025, sender="alerts@csrc.local", staff_recipient="staff@csrc.local", lab_recipient="lab-test@csrc.local")


    def test_production_email_has_staff_recipient(self):
        request = NotificationRequest("abc123", "111", "window_left_open", "window_open_while_unoccupied")
        msg = self.mailer.build_message(request)

        self.assertEqual("staff@csrc.local", msg["To"])
        self.assertIn("Room 111", msg["Subject"])


    def test_lab_email_is_clearly_labeled_and_isolated(self):
        request = NotificationRequest("abc123", "LAB-1", "window_left_open", "window_open_while_unoccupied", lab=True, session_id="1a2b3c4d")
        msg = self.mailer.build_message(request)

        self.assertEqual("lab-test@csrc.local", msg["To"])
        self.assertIn("LAB TEST", msg["Subject"])
        self.assertIn("NOT A REAL CAMPUS ALERT", msg.get_content())


    @patch("services.notification.mailer.smtplib.SMTP")
    def test_mailer_uses_actual_smtp_send_message(self, smtp):
        request = NotificationRequest("abc123", "111", "window_left_open", "window_open_while_unoccupied")
        self.mailer.deliver(request)

        smtp.assert_called_once_with("mailpit", 1025, timeout=5.0)
        smtp.return_value.__enter__.return_value.send_message.assert_called_once()


if __name__ == "__main__":
    unittest.main()
