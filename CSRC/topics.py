from __future__ import annotations

from dataclasses import dataclass

ROOT_TOPIC = "CSRC"

WINDOW_SENSOR = "window"
OCCUPANCY_SENSOR = "occupancy"
MOTION_SENSOR="motion"
TEMPERATURE_SENSOR = "temperature"
CO2_SENSOR = "co2"
POWER_SENSOR = "power"

BOOLEAN_SENSORS = {
    WINDOW_SENSOR,
    OCCUPANCY_SENSOR,
    MOTION_SENSOR,
}

NUMERIC_SENSORS = {
    TEMPERATURE_SENSOR,
    CO2_SENSOR,
    POWER_SENSOR,
}

SUPPORTED_SENSORS = BOOLEAN_SENSORS | NUMERIC_SENSORS


@dataclass(frozen=True, slots=True)
class SensorTopic:
    room_id: str
    sensor: str


def parse_sensor_topic(topic: str) -> SensorTopic | None:
    parts = topic.split("/")

    if len(parts) != 5:
        return None

    root, room_segment, room_id, sensor_segment, sensor = parts

    if root != ROOT_TOPIC:
        return None
    if room_segment != "room" or sensor_segment != "sensor":
        return None
    if not room_id:
        return None
    if sensor not in SUPPORTED_SENSORS:
        return None

    return SensorTopic(room_id=room_id, sensor=sensor)


def parse_room_state_topic(topic: str) -> str | None:
    parts = topic.split("/")

    if len(parts) != 4:
        return None

    root, room_segment, room_id, state_segment = parts

    if root != ROOT_TOPIC:
        return None
    if room_segment != "room":
        return None
    if state_segment != "state":
        return None
    if not room_id or room_id == "+":
        return None

    return room_id


def sensor_topic(room_id: str, sensor: str) -> str:
    if not room_id:
        raise ValueError("room_id must not be empty")
    if sensor not in SUPPORTED_SENSORS:
        raise ValueError(f"Unsupported sensor: {sensor}. Sensor must be one of {SUPPORTED_SENSORS}")

    return f"{ROOT_TOPIC}/room/{room_id}/sensor/{sensor}"


def room_state_topic(room_id: str) -> str:
    if not room_id:
        raise ValueError("room_id must not be empty")

    return f"{ROOT_TOPIC}/room/{room_id}/state"


def room_state_subscription() -> str:
    return f"{ROOT_TOPIC}/room/+/state"


def alert_command_topic(room_id: str) -> str:
    if not room_id:
        raise ValueError("room_id must not be empty")

    return f"{ROOT_TOPIC}/room/{room_id}/command/alert"


def hvac_command_topic(room_id: str) -> str:
    if not room_id:
        raise ValueError("room_id must not be empty")

    return f"{ROOT_TOPIC}/room/{room_id}/command/hvac"


def light_command_topic(room_id: str) -> str:
    if not room_id:
        raise ValueError("room_id must not be empty")
    return f"{ROOT_TOPIC}/room/{room_id}/command/light"
