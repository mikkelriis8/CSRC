
import os
from functools import lru_cache

from azure.data.tables import TableServiceClient
from azure.identity import DefaultAzureCredential


@lru_cache(maxsize=1)
def get_table_service_client():
    endpoint = os.environ["TABLE_SERVICE_URL"]

    credential = DefaultAzureCredential()

    return TableServiceClient(
        endpoint=endpoint,
        credential=credential
    )


def get_room_state_client():
    return get_table_service_client().get_table_client("RoomState")


def get_room_events_client():
    return get_table_service_client().get_table_client("RoomEvents")
