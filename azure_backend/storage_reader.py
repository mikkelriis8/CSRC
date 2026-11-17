
from table_storage import get_room_state_client


import json
from heapq import nlargest

from table_storage import (
    get_room_state_client,
    get_room_events_client,
)


def read_room_state(room_id):
    """Read the latest sensor states for one room."""

    table_client = get_room_state_client()

    # Read only records belonging to this room.
    entities = table_client.query_entities(
        query_filter="PartitionKey eq @room_id",
        parameters={"room_id": room_id},
    )

    states = []

    for entity in entities:
        states.append({
            "sensor": entity["RowKey"],
            "topic": entity.get("Topic"),
            "value": entity.get("Value"),
            "event_time": entity.get("EventTime"),
            "source_id": entity.get("SourceId"),
            "sequence": entity.get("Sequence"),
            "event_id": entity.get("EventId"),
        })

    states.sort(key=lambda item: item["sensor"])

    return states

def read_room_history(room_id, limit=20):
    """Read the latest stored events for one room."""

    table_client = get_room_events_client()

    # Read historical events belonging to Room 111.
    entities = table_client.query_entities(
        query_filter="PartitionKey eq @room_id",
        parameters={"room_id": room_id},
    )

    # Select the 20 newest events by event time.
    latest = nlargest(
        limit,
        entities,
        key=lambda entity: entity.get("EventTime") or "",
    )

    events = []

    for entity in latest:
        try:
            payload = json.loads(
                entity.get("PayloadJson") or "{}"
            )
        except (TypeError, ValueError):
            payload = {}

        value = (
            payload.get("value")
            if isinstance(payload, dict)
            else None
        )

        events.append({
            "event_time": entity.get("EventTime"),
            "topic": entity.get("Topic"),
            "value": value,
        })

    return events
