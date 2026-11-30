from __future__ import annotations

import math
from dataclasses import dataclass

from CSRC import topics

# The deployed Azure API currently uses a room-111-specific contract.
ROOM_ID = "111"
AZURE_ROOT = f"campus/rooms/{ROOM_ID}/"
SENSOR_NAMES = (topics.WINDOW_SENSOR, topics.MOTION_SENSOR,
                topics.TEMPERATURE_SENSOR, topics.CO2_SENSOR)


@dataclass(frozen=True, slots=True)
class CloudState:
    topic: str
    source_id: str
    value: bool | str | int | float


def subscriptions() -> list[str]:
    return [*(topics.sensor_topic(ROOM_ID, sensor) for sensor in SENSOR_NAMES),
            topics.room_state_topic(ROOM_ID), topics.hvac_command_topic(ROOM_ID)]


def adapt_message(topic: str, data: object) -> list[CloudState]:
    if topic not in subscriptions():
        return []
    if not isinstance(data, dict):
        raise ValueError("Cloud input must be a JSON object")

    sensor_topic = topics.parse_sensor_topic(topic)
    if sensor_topic is not None:
        sensor = sensor_topic.sensor
        value = data.get("value")
        if sensor in (topics.WINDOW_SENSOR, topics.MOTION_SENSOR):
            if type(value) is not bool:
                raise ValueError(f"{sensor} must be Boolean")
            if sensor == topics.WINDOW_SENSOR:
                value = "OPEN" if value else "CLOSED"
        else:
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError(f"{sensor} must be a finite number")
            if sensor == topics.CO2_SENSOR:
                if value < 0:
                    raise ValueError("CO2 cannot be negative")
                value = round(value)
            else:
                value = float(value)
        return [CloudState(f"{AZURE_ROOT}sensors/{sensor}/state", f"{sensor}-{ROOM_ID}", value)]

    if topic == topics.room_state_topic(ROOM_ID):
        if data.get("room_id") != ROOM_ID:
            raise ValueError("Room ID does not match the Azure contract")
        room_in_use = data.get("room_in_use")
        alert_active = data.get("alert_active")
        if room_in_use is not None and type(room_in_use) is not bool:
            raise ValueError("room_in_use must be Boolean or null")
        if type(alert_active) is not bool:
            raise ValueError("alert_active must be Boolean")
        states = []
        if room_in_use is not None:
            states.append(CloudState(AZURE_ROOT + "decision/room_use/state", f"room-use-{ROOM_ID}", room_in_use))
        states.append(CloudState(AZURE_ROOT + "decision/alarm/state", f"alarm-{ROOM_ID}", "ON" if alert_active else "OFF"))
        return states

    mode = data.get("mode")
    if not isinstance(mode, str) or mode not in {"off", "auto", "ventilate", "heat", "cool"}:
        raise ValueError("Invalid HVAC mode")
    return [CloudState(AZURE_ROOT + "hvac/requested/state", f"hvac-{ROOM_ID}", "OFF" if mode == "off" else "ON")]
