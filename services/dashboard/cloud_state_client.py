
import json
import os

from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class CloudStateError(Exception):
    """Error when reading cloud state from Azure."""
    pass


def fetch_cloud_room_state():
    """Read the latest Room 111 state from Azure Functions."""

    url = os.getenv("AZURE_STATE_URL", "").strip()
    key = os.getenv("AZURE_READ_FUNCTION_KEY", "").strip()

    if not url or not key:
        raise CloudStateError(
            "Azure cloud state configuration is missing"
        )

    request = Request(
        url,
        headers={
            "x-functions-key": key,
            "Accept": "application/json"
        },
        method="GET"
    )

    try:
        with urlopen(request, timeout=10) as response:
            data = json.load(response)

    except HTTPError as error:
        raise CloudStateError(
            f"Azure API returned HTTP {error.code}"
        ) from error

    except (URLError, TimeoutError) as error:
        raise CloudStateError(
            "Cannot connect to Azure API"
        ) from error

    except (ValueError, UnicodeDecodeError) as error:
        raise CloudStateError(
            "Invalid JSON response from Azure"
        ) from error

    if not isinstance(data, dict) or not isinstance(
        data.get("states"), list
    ):
        raise CloudStateError(
            "Unexpected Azure response format"
        )

    return data

def fetch_cloud_room_history():
    """Read the latest 20 events from Azure Table Storage."""

    state_url = os.getenv("AZURE_STATE_URL", "").strip()
    key = os.getenv("AZURE_HISTORY_FUNCTION_KEY", "").strip()

    if not state_url or not key:
        raise CloudStateError(
            "Azure history configuration is missing"
        )

    history_url = state_url.rsplit("/", 1)[0] + "/history"

    request = Request(
        history_url,
        headers={
            "x-functions-key": key,
            "Accept": "application/json",
        },
        method="GET",
    )

    try:
        with urlopen(request, timeout=10) as response:
            data = json.load(response)

    except HTTPError as error:
        raise CloudStateError(
            f"Azure History API returned HTTP {error.code}"
        ) from error

    except (URLError, TimeoutError) as error:
        raise CloudStateError(
            "Cannot connect to Azure History API"
        ) from error

    except (ValueError, UnicodeDecodeError) as error:
        raise CloudStateError(
            "Invalid JSON response from Azure History API"
        ) from error

    if not isinstance(data, dict) or not isinstance(
        data.get("events"), list
    ):
        raise CloudStateError(
            "Unexpected Azure History response format"
        )

    return data
