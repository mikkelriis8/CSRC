
import json
from datetime import datetime, timezone


def build_envelope(topic, payload_bytes, retained):
    """Convert an MQTT message into an Azure-compatible envelope."""

    # 1. Decode MQTT payload and parse JSON.
    payload = json.loads(
        payload_bytes.decode("utf-8"),
        parse_constant=lambda value: (_ for _ in ()).throw(
            ValueError(f"Invalid JSON constant: {value}")
        ),
    )

    if not isinstance(payload, dict):
        raise ValueError("MQTT payload must be a JSON object")

    # 2. Record the time when the Edge receives the message.
    received_time = datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    ).replace("+00:00", "Z")

    # 3. Build the envelope expected by Azure Backend.
    envelope = {
        "topic": topic,
        "payload": payload,
        "edge_received_time": received_time,
        "mqtt_retained": bool(retained),
    }

    return envelope
