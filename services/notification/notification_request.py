from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from CSRC.notification.notification_topics import NotificationTopic

_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


@dataclass(frozen=True, slots=True)
class NotificationRequest:
    event_id: str
    room_id: str
    notification_type: str
    reason: str
    lab: bool = False
    session_id: str | None = None

    @classmethod
    def from_payload(cls, topic: NotificationTopic, payload: Any) -> "NotificationRequest":
        if not isinstance(payload, dict):
            raise ValueError("Notification payload must be a JSON object")

        event_id = payload.get("event_id")
        room_id = payload.get("room_id")
        notification_type = payload.get("notification_type")
        reason = payload.get("reason")

        if not isinstance(event_id, str) or not _SAFE_ID.fullmatch(event_id):
            raise ValueError("Invalid event_id")
        if not isinstance(room_id, str) or not _SAFE_ID.fullmatch(room_id) or room_id != topic.room_id:
            raise ValueError("room_id does not match notification topic")
        if notification_type != "window_left_open":
            raise ValueError("Unsupported notification_type")
        if reason != "window_open_while_unoccupied":
            raise ValueError("Unsupported notification reason")
        if payload.get("lab", False) is not topic.lab:
            raise ValueError("Lab flag does not match notification topic")

        if topic.lab:
            if payload.get("session_id") != topic.session_id or not _SAFE_ID.fullmatch(topic.session_id or ""):
                raise ValueError("Lab session_id does not match notification topic")
            if payload.get("test") is not True:
                raise ValueError("Lab notification must be explicitly marked as a test")
        else:
            if payload.get("session_id") is not None or payload.get("test") is True:
                raise ValueError("Unexpected lab metadata in production notification")

        return cls(
            event_id=event_id,
            room_id=room_id,
            notification_type=notification_type,
            reason=reason,
            lab=topic.lab,
            session_id=topic.session_id,
        )
