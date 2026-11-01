from __future__ import annotations

from dataclasses import dataclass

from CSRC import topics


LAB_SEGMENT = "lab"
CONTROL_SEGMENT = "control"
EVENT_SEGMENT = "event"
ROOM_SEGMENT = "room"
SENSOR_SEGMENT = "sensor"
STATE_SEGMENT = "state"
COMMAND_SEGMENT = "command"


@dataclass(frozen=True, slots=True)
class LabSensorTopic:
    session_id: str
    room_id: str
    sensor: str


@dataclass(frozen=True, slots=True)
class LabControlTopic:
    session_id: str
    command: str


@dataclass(frozen=True, slots=True)
class LabStateTopic:
    session_id: str
    room_id: str


def lab_sensor_subscription() -> str:
    return f"{topics.ROOT_TOPIC}/{LAB_SEGMENT}/+/{ROOM_SEGMENT}/+/{SENSOR_SEGMENT}/+"


def lab_control_subscription() -> str:
    return f"{topics.ROOT_TOPIC}/{LAB_SEGMENT}/+/{CONTROL_SEGMENT}/+"


def lab_state_subscription() -> str:
    return f"{topics.ROOT_TOPIC}/{LAB_SEGMENT}/+/{ROOM_SEGMENT}/+/{STATE_SEGMENT}"


def lab_event_subscription() -> str:
    return f"{topics.ROOT_TOPIC}/{LAB_SEGMENT}/+/{EVENT_SEGMENT}"


def lab_sensor_topic(session_id: str, room_id: str, sensor: str) -> str:
    _validate_segment(session_id, "session_id")
    _validate_segment(room_id, "room_id")

    if sensor not in topics.SUPPORTED_SENSORS:
        raise ValueError(f"Unsupported sensor: {sensor}")

    return (
        f"{topics.ROOT_TOPIC}/{LAB_SEGMENT}/{session_id}/"
        f"{ROOM_SEGMENT}/{room_id}/{SENSOR_SEGMENT}/{sensor}"
    )


def lab_control_topic(session_id: str, command: str) -> str:
    _validate_segment(session_id, "session_id")
    _validate_segment(command, "command")
    return f"{topics.ROOT_TOPIC}/{LAB_SEGMENT}/{session_id}/{CONTROL_SEGMENT}/{command}"


def lab_state_topic(session_id: str, room_id: str) -> str:
    _validate_segment(session_id, "session_id")
    _validate_segment(room_id, "room_id")
    return (
        f"{topics.ROOT_TOPIC}/{LAB_SEGMENT}/{session_id}/"
        f"{ROOM_SEGMENT}/{room_id}/{STATE_SEGMENT}"
    )


def lab_event_topic(session_id: str) -> str:
    _validate_segment(session_id, "session_id")
    return f"{topics.ROOT_TOPIC}/{LAB_SEGMENT}/{session_id}/{EVENT_SEGMENT}"


def lab_command_topic(session_id: str, room_id: str, command: str) -> str:
    _validate_segment(session_id, "session_id")
    _validate_segment(room_id, "room_id")
    _validate_segment(command, "command")
    return (
        f"{topics.ROOT_TOPIC}/{LAB_SEGMENT}/{session_id}/"
        f"{ROOM_SEGMENT}/{room_id}/{COMMAND_SEGMENT}/{command}"
    )


def parse_lab_sensor_topic(topic: str) -> LabSensorTopic | None:
    parts = topic.split("/")

    if len(parts) != 7:
        return None

    root, lab, session_id, room_segment, room_id, sensor_segment, sensor = parts

    if root != topics.ROOT_TOPIC or lab != LAB_SEGMENT:
        return None
    if room_segment != ROOM_SEGMENT or sensor_segment != SENSOR_SEGMENT:
        return None
    if not _is_valid_segment(session_id) or not _is_valid_segment(room_id):
        return None
    if sensor not in topics.SUPPORTED_SENSORS:
        return None

    return LabSensorTopic(session_id, room_id, sensor)


def parse_lab_control_topic(topic: str) -> LabControlTopic | None:
    parts = topic.split("/")

    if len(parts) != 5:
        return None

    root, lab, session_id, control_segment, command = parts

    if root != topics.ROOT_TOPIC or lab != LAB_SEGMENT:
        return None
    if control_segment != CONTROL_SEGMENT:
        return None
    if not _is_valid_segment(session_id) or not _is_valid_segment(command):
        return None

    return LabControlTopic(session_id, command)


def parse_lab_state_topic(topic: str) -> LabStateTopic | None:
    parts = topic.split("/")

    if len(parts) != 6:
        return None

    root, lab, session_id, room_segment, room_id, state_segment = parts

    if root != topics.ROOT_TOPIC or lab != LAB_SEGMENT:
        return None
    if room_segment != ROOM_SEGMENT or state_segment != STATE_SEGMENT:
        return None
    if not _is_valid_segment(session_id) or not _is_valid_segment(room_id):
        return None

    return LabStateTopic(session_id, room_id)


def parse_lab_event_topic(topic: str) -> str | None:
    parts = topic.split("/")

    if len(parts) != 4:
        return None

    root, lab, session_id, event_segment = parts

    if root != topics.ROOT_TOPIC or lab != LAB_SEGMENT:
        return None
    if event_segment != EVENT_SEGMENT:
        return None
    if not _is_valid_segment(session_id):
        return None

    return session_id


def _validate_segment(value: str, name: str) -> None:
    if not _is_valid_segment(value):
        raise ValueError(f"{name} must be a non-empty MQTT topic segment")


def _is_valid_segment(value: str) -> bool:
    return bool(value) and "/" not in value and "+" not in value and "#" not in value
