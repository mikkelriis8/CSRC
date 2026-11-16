
import math


from datetime import datetime, timezone
from uuid import uuid4

from sqlite_buffer import get_next_sequence

# Local and Azure MQTT topic prefixes.
LOCAL_PREFIX = "CSRC/room/111/sensor/"
AZURE_PREFIX = "campus/rooms/111/sensors/"

SUPPORTED_SENSORS = {
    "window",
    "motion",
    "temperature",
    "co2",
}


def adapt_sensor_message(topic, data):
    """Convert a local sensor message into Azure-compatible state data."""

    # Ignore topics that are not sensor messages.
    if not topic.startswith(LOCAL_PREFIX):
        return []

    sensor = topic[len(LOCAL_PREFIX):]

    # Occupancy is handled by Logic Controller as room_in_use.
    if sensor == "occupancy":
        return []

    if sensor not in SUPPORTED_SENSORS:
        return []

    # Validate the local JSON structure.
    if not isinstance(data, dict) or "value" not in data:
        raise ValueError("Sensor payload must contain 'value'")

    value = data["value"]

    # Convert Boolean sensor values.
    if sensor in ("window", "motion"):

        if not isinstance(value, bool):
            raise ValueError(f"{sensor} must be Boolean")

        if sensor == "window":
            value = "OPEN" if value else "CLOSED"

    # Convert numeric sensor values.
    else:
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError(f"{sensor} must be a finite number")

        if sensor == "co2":
            if value < 0:
                raise ValueError("CO2 cannot be negative")

            value = int(round(value))

        else:
            value = float(value)

    # Return data ready for event metadata generation.
    return [{
        "topic": f"{AZURE_PREFIX}{sensor}/state",
        "source_id": f"{sensor}-111",
        "value": value,
    }]



LOCAL_ROOM_STATE = "CSRC/room/111/state"
LOCAL_HVAC_COMMAND = "CSRC/room/111/command/hvac"

AZURE_ROOT = "campus/rooms/111/"


def adapt_logic_message(topic, data):
    """Convert local Logic Controller messages into Azure state data."""

    if topic not in (LOCAL_ROOM_STATE, LOCAL_HVAC_COMMAND):
        return []

    if not isinstance(data, dict):
        raise ValueError("Logic Controller payload must be a JSON object")

    # Case 1: Combined Room State
    if topic == LOCAL_ROOM_STATE:

        if data.get("room_id") != "111":
            raise ValueError("Invalid room_id")

        messages = []

        # Room usage decision
        room_in_use = data.get("room_in_use")

        if room_in_use is not None:
            if not isinstance(room_in_use, bool):
                raise ValueError("room_in_use must be Boolean or null")

            messages.append({
                "topic": AZURE_ROOT + "decision/room_use/state",
                "source_id": "room-use-111",
                "value": room_in_use,
            })

        # Alarm state
        alert_active = data.get("alert_active")

        if not isinstance(alert_active, bool):
            raise ValueError("alert_active must be Boolean")

        messages.append({
            "topic": AZURE_ROOT + "decision/alarm/state",
            "source_id": "alarm-111",
            "value": "ON" if alert_active else "OFF",
        })

        return messages

    # Case 2: HVAC Command
    mode = data.get("mode")

    allowed_modes = {
        "off", "auto", "ventilate", "heat", "cool"
    }

    if not isinstance(mode, str) or mode not in allowed_modes:
        raise ValueError("Invalid HVAC mode")

    hvac_value = "OFF" if mode == "off" else "ON"

    return [{
        "topic": AZURE_ROOT + "hvac/requested/state",
        "source_id": "hvac-111",
        "value": hvac_value,
    }]



def add_event_metadata(mapped_message, sequence):
    """
    Add the metadata required by Azure Backend.

    The sequence number must come from persistent storage.
    """

    if (
        isinstance(sequence, bool)
        or not isinstance(sequence, int)
        or sequence < 1
    ):
        raise ValueError("sequence must be a positive integer")

    event_time = (
        datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )

    return {
        "topic": mapped_message["topic"],
        "payload": {
            "event_id": str(uuid4()),
            "event_time": event_time,
            "room_id": "111",
            "source_id": mapped_message["source_id"],
            "value": mapped_message["value"],
            "sequence": sequence,
        },
    }




def adapt_message(topic, data):
    """
    Convert a local MQTT message into Azure-compatible
    messages with automatically generated metadata.
    """

    # Step 1: Try Sensor Mapping.
    mapped_messages = adapt_sensor_message(topic, data)

    # Step 2: Try Logic Controller Mapping.
    if not mapped_messages:
        mapped_messages = adapt_logic_message(topic, data)

    # Step 3: Add metadata to each mapped message.
    azure_messages = []

    for message in mapped_messages:

        sequence = get_next_sequence(message["source_id"])

        azure_message = add_event_metadata(
            message,
            sequence
        )

        azure_messages.append(azure_message)

    return azure_messages
