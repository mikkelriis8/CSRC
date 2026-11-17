
from azure.core.exceptions import ResourceExistsError
from azure.data.tables import UpdateMode

from storage_mapper import build_storage_entities
from table_storage import (
    get_room_state_client,
    get_room_events_client,
)

from azure.core import MatchConditions
from azure.core.exceptions import (
    ResourceNotFoundError,
    HttpResponseError,
)
from state_order import is_newer_state




def persist_envelope(envelope):
    """Save an already-validated message to Azure Table Storage."""

    state_entity, event_entity = build_storage_entities(envelope)

    events_client = get_room_events_client()

    # 1. Save the historical event.
    try:
        events_client.create_entity(entity=event_entity)
        event_created = True

    except ResourceExistsError:
        # A retry may send the same event_id again.
        existing = events_client.get_entity(
            partition_key=event_entity["PartitionKey"],
            row_key=event_entity["RowKey"],
        )

        if (
            existing.get("Topic") != event_entity["Topic"]
            or existing.get("PayloadJson") != event_entity["PayloadJson"]
        ):
            raise ValueError(
                "event_id already exists with different data"
            )

        event_created = False


    # 2. Update RoomState only if the incoming state is newer.
    state_updated = False

    if state_entity is not None:
        state_client = get_room_state_client()

        state_updated = save_state_if_newer(
            state_client,
            state_entity
        )

    # 3. Report success only after both writes complete.
    return {
        "event_id": event_entity["RowKey"],
        "event_created": event_created,
        "state_updated": state_updated,
    }



def save_state_if_newer(state_client, state_entity, max_retries=5):
    """Safely update RoomState only when the incoming state is newer."""

    partition_key = state_entity["PartitionKey"]
    row_key = state_entity["RowKey"]

    for _ in range(max_retries):

        # Step 1: Read the current state.
        try:
            current = state_client.get_entity(
                partition_key=partition_key,
                row_key=row_key,
            )

        except ResourceNotFoundError:
            # Step 2: No state exists yet.
            try:
                state_client.create_entity(entity=state_entity)
                return True

            except ResourceExistsError:
                # Another request created it first.
                # Read again and compare.
                continue

        # Step 3: Reject an older or equal state.
        if not is_newer_state(state_entity, current):
            return False

        # Step 4: Read the current ETag.
        etag = current.metadata.get("etag")

        if not etag:
            raise RuntimeError("Missing ETag for RoomState")

        # Step 5: Update only if the record has not changed.
        try:
            state_client.update_entity(
                entity=state_entity,
                mode=UpdateMode.REPLACE,
                etag=etag,
                match_condition=MatchConditions.IfNotModified,
            )

            return True

        except HttpResponseError as exc:
            if exc.status_code in (404, 412):
                # State was removed or modified concurrently.
                # Retry with a fresh read.
                continue

            raise

    raise RuntimeError(
        "RoomState update failed after concurrent retries"
    )
