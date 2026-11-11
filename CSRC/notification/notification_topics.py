from __future__ import annotations

from dataclasses import dataclass

from CSRC import topics


@dataclass(frozen=True, slots=True)
class NotificationTopic:
    room_id: str
    lab: bool
    session_id: str | None = None


def _segment(value: str) -> str:
    if not isinstance(value, str) or not value or any(c in value for c in ("/", "+", "#")):
        raise ValueError("Invalid MQTT topic segment")
    return value


def production_notification_topic(room_id: str) -> str:
    return f"{topics.ROOT_TOPIC}/room/{_segment(room_id)}/notification/request"


def lab_notification_topic(session_id: str, room_id: str) -> str:
    return f"{topics.ROOT_TOPIC}/lab/{_segment(session_id)}/room/{_segment(room_id)}/notification/request"


def notification_subscriptions() -> list[str]:
    return [
        f"{topics.ROOT_TOPIC}/room/+/notification/request",
        f"{topics.ROOT_TOPIC}/lab/+/room/+/notification/request",
    ]


def parse_notification_topic(topic: str) -> NotificationTopic | None:
    parts = topic.split("/")
    if len(parts) == 5 and parts[:2] == [topics.ROOT_TOPIC, "room"] and parts[3:] == ["notification", "request"]:
        try:
            return NotificationTopic(room_id=_segment(parts[2]), lab=False)
        except ValueError:
            return None
    if len(parts) == 7 and parts[:2] == [topics.ROOT_TOPIC, "lab"] and parts[3] == "room" and parts[5:] == ["notification", "request"]:
        try:
            return NotificationTopic(room_id=_segment(parts[4]), lab=True, session_id=_segment(parts[2]))
        except ValueError:
            return None
    return None
