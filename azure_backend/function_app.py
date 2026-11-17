"""Azure Functions Python v2: temporary cloud connectivity + schema smoke test.

IMPORTANT: test-ingest DOES NOT store data. Never point the production
Cloud Uploader at this endpoint or acknowledge durable delivery based on it.
"""
import json
import logging

import azure.functions as func
from validator import ContractError, validate_envelope

from table_storage import get_room_state_client, get_room_events_client

from storage_writer import persist_envelope

from storage_reader import read_room_state, read_room_history

app = func.FunctionApp()
MAX_BYTES = 64 * 1024


def _response(payload, status):
    return func.HttpResponse(
        body=json.dumps(payload, ensure_ascii=False, allow_nan=False),
        status_code=status,
        mimetype='application/json',
    )


@app.route(route='health', methods=['GET'], auth_level=func.AuthLevel.ANONYMOUS)
def health(req: func.HttpRequest) -> func.HttpResponse:
    """Non-sensitive reachability test; reports NO storage capability."""
    return _response({'service': 'campus-cloud-test', 'status': 'ok', 'storage': 'not_configured'}, 200)


@app.route(route='test-ingest', methods=['POST'], auth_level=func.AuthLevel.FUNCTION)
def test_ingest(req: func.HttpRequest) -> func.HttpResponse:
    """Only tests HTTPS POST and basic contract validity (no persistence)."""
    if req.headers.get('content-type', '').split(';', 1)[0].strip().lower() != 'application/json':
        return _response({'status': 'rejected', 'error': 'Content-Type must be application/json'}, 415)
    raw = req.get_body()
    if len(raw) > MAX_BYTES:
        return _response({'status': 'rejected', 'error': 'Payload exceeds 64 KiB'}, 413)
    try:
        # Python's default JSON decoder accepts NaN/Infinity, which are not valid JSON.
        def reject_constant(value):
            raise ValueError(f'Invalid JSON value: {value}')
        envelope = json.loads(raw.decode('utf-8'), parse_constant=reject_constant)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        return _response({'status': 'rejected', 'error': f'Invalid JSON: {exc}'}, 400)
    try:
        receipt = validate_envelope(envelope)
    except (ContractError, TypeError, ValueError) as exc:
        return _response({'status': 'rejected', 'error': str(exc), 'persisted': False}, 422)
    logging.info('Validated test message room=%s topic=%s event_id=%s', receipt['room_id'], receipt['topic'], receipt['event_id'])
    return _response({
        'status': 'validated_only',
        'persisted': False,
        'warning': 'TEST ONLY: no Azure Table Storage write has occurred',
        **receipt,
    }, 200)


@app.route(
    route="storage-health",
    methods=["GET"],
    auth_level=func.AuthLevel.FUNCTION
)
def storage_health(req: func.HttpRequest) -> func.HttpResponse:
    """Check read access to both Azure Table Storage tables."""

    try:
        state_client = get_room_state_client()
        events_client = get_room_events_client()

        # Force a real read request to each table.
        next(iter(state_client.list_entities(results_per_page=1)), None)
        next(iter(events_client.list_entities(results_per_page=1)), None)

        return _response({
            "status": "ok",
            "storage": "connected",
            "tables": ["RoomState", "RoomEvents"]
        }, 200)

    except Exception:
        logging.exception("Azure Table Storage connection failed")

        return _response({
            "status": "error",
            "storage": "unavailable"
        }, 503)



@app.route(
    route="ingest",
    methods=["POST"],
    auth_level=func.AuthLevel.FUNCTION
)
def ingest(req: func.HttpRequest) -> func.HttpResponse:
    """Validate and persist incoming sensor data."""

    # 1. Check HTTP Content-Type.
    content_type = req.headers.get(
        "content-type", ""
    ).split(";", 1)[0].strip().lower()

    if content_type != "application/json":
        return _response({
            "status": "rejected",
            "error": "Content-Type must be application/json"
        }, 415)

    # 2. Check request size.
    raw = req.get_body()

    if len(raw) > MAX_BYTES:
        return _response({
            "status": "rejected",
            "error": "Payload exceeds 64 KiB"
        }, 413)

    # 3. Parse JSON.
    try:
        def reject_constant(value):
            raise ValueError(f"Invalid JSON value: {value}")

        envelope = json.loads(
            raw.decode("utf-8"),
            parse_constant=reject_constant
        )

    except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
        return _response({
            "status": "rejected",
            "error": "Invalid JSON"
        }, 400)

    # 4. Validate the message contract.
    try:
        receipt = validate_envelope(envelope)

    except (ContractError, TypeError, ValueError) as exc:
        return _response({
            "status": "rejected",
            "error": str(exc),
            "persisted": False
        }, 422)

    # 5. Save to Azure Table Storage.
    try:
        result = persist_envelope(envelope)

    except ValueError:
        logging.warning("Conflicting event_id received")
        return _response({
            "status": "conflict",
            "error": "event_id conflicts with existing data",
            "persisted": False
        }, 409)

    except Exception:
        logging.exception("Failed to persist sensor data")
        return _response({
            "status": "error",
            "error": "Storage operation failed",
            "persisted": False
        }, 503)

    # 6. Return success only after storage operations complete.
    return _response({
        "status": "stored",
        "persisted": True,
        **receipt,
        **result
    }, 201 if result["event_created"] else 200)



@app.route(
    route="rooms/111/state",
    methods=["GET"],
    auth_level=func.AuthLevel.FUNCTION
)
def get_room_state(req: func.HttpRequest) -> func.HttpResponse:
    """Return the latest sensor states for room 111."""

    try:
        # Read the current states from Azure Table Storage.
        states = read_room_state("111")

    except Exception:
        logging.exception("Failed to read room state")

        return _response({
            "status": "error",
            "error": "Unable to read room state"
        }, 503)

    # Return the stored data as JSON.
    return _response({
        "room_id": "111",
        "count": len(states),
        "states": states
    }, 200)


@app.route(
    route="rooms/111/history",
    methods=["GET"],
    auth_level=func.AuthLevel.FUNCTION
)
def get_room_history(req: func.HttpRequest) -> func.HttpResponse:
    """Return the latest 20 stored events for Room 111."""

    try:
        events = read_room_history("111", limit=20)

    except Exception:
        logging.exception("Failed to read room history")

        return _response({
            "status": "error",
            "error": "Unable to read room history"
        }, 503)

    return _response({
        "room_id": "111",
        "count": len(events),
        "events": events
    }, 200)
