
import json


def build_storage_entities(envelope):
    """Convert a validated envelope into Azure Table entities."""

    payload = envelope["payload"]
    topic = envelope["topic"]
    room_id = payload["room_id"]

    common = {
        "PartitionKey": room_id,
        "Topic": topic,
        "EventTime": payload["event_time"],
        "SourceId": payload["source_id"],
        "Sequence": payload["sequence"],
        "EdgeReceivedTime": envelope["edge_received_time"],
        "MqttRetained": envelope["mqtt_retained"],
    }

    # Historical record: one row per event_id.
    event_entity = {
        **common,
        "RowKey": payload["event_id"],
        "PayloadJson": json.dumps(payload, ensure_ascii=False),
    }

    # Decision events do not have a sensor state value.
    if topic.endswith("/decision/events"):
        return None, event_entity

    # Current state: one row per state topic.
    topic_suffix = topic.split(f"campus/rooms/{room_id}/", 1)[1]

    state_entity = {
        **common,
        "RowKey": topic_suffix.replace("/", "_"),
        "EventId": payload["event_id"],
        "Value": payload["value"],
    }

    return state_entity, event_entity
