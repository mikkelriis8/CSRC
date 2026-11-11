from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage

from services.notification.notification_request import NotificationRequest


class SMTPMailer:
    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
        sender: str | None = None,
        staff_recipient: str | None = None,
        lab_recipient: str | None = None,
        timeout: float = 5.0,
    ) -> None:
        self.host = host or os.getenv("SMTP_HOST", "localhost")
        self.port = port if port is not None else int(os.getenv("SMTP_PORT", "1025"))
        self.sender = sender or os.getenv("NOTIFICATION_FROM", "alerts@csrc.local")
        self.staff_recipient = staff_recipient or os.getenv("STAFF_NOTIFICATION_RECIPIENT", "staff@csrc.local")
        self.lab_recipient = lab_recipient or os.getenv("LAB_NOTIFICATION_RECIPIENT", "lab-test@csrc.local")
        self.timeout = timeout

    def build_message(self, request: NotificationRequest) -> EmailMessage:
        msg = EmailMessage()
        msg["From"] = self.sender
        msg["To"] = self.lab_recipient if request.lab else self.staff_recipient
        label = "CSRC LAB TEST" if request.lab else "CSRC Alert"
        msg["Subject"] = f"[{label}] Window left open — Room {request.room_id}"
        body = (
            f"{'LAB TEST — NOT A REAL CAMPUS ALERT' if request.lab else 'Campus Smart Room Control alert'}\n\n"
            f"Room: {request.room_id}\n"
            f"Issue: Window remains open while the room is not in use.\n"
            f"Escalation: Alert remained active for the configured notification delay.\n"
            f"Event ID: {request.event_id}\n"
        )
        if request.lab:
            body += f"Lab session: {request.session_id}\n"
        msg.set_content(body)
        return msg

    def deliver(self, request: NotificationRequest) -> None:
        msg = self.build_message(request)
        with smtplib.SMTP(self.host, self.port, timeout=self.timeout) as smtp:
            smtp.send_message(msg)
