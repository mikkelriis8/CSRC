"""Small dependency-free validator for the temporary test endpoint.

Only an integration smoke-test contract. Not a replacement for the complete,
group-approved JSON Schemas or durable Azure ingestion.
"""
import math
import re
from datetime import datetime
from uuid import UUID


class ContractError(ValueError):
    pass


ROOM_ID = '111'
PREFIX = f'campus/rooms/{ROOM_ID}/'
STATE_RULES = {
    'sensors/motion/state': ('boolean', None),
    'sensors/window/state': ('enum', {'OPEN', 'CLOSED'}),
    'sensors/temperature/state': ('number', None),
    'sensors/co2/state': ('nonnegative_integer', None),
    'sensors/light/state': ('enum', {'ON', 'OFF'}),
    'sensors/door/state': ('enum', {'OPEN', 'CLOSED'}),
    'decision/room_use/state': ('boolean', None),
    'decision/alarm/state': ('enum', {'ON', 'OFF'}),
    'hvac/requested/state': ('enum', {'ON', 'OFF'}),
}
EVENT_TOPIC = 'decision/events'
ALLOWED_EVENT_TYPES = {'ALARM_ACTIVATED', 'ALARM_CLEARED', 'STAFF_NOTIFICATION_REQUESTED'}


def _object(value, label):
    if not isinstance(value, dict):
        raise ContractError(f'{label} must be a JSON object')


def _keys(data, required, label):
    missing = sorted(set(required) - set(data))
    extra = sorted(set(data) - set(required))
    if missing or extra:
        raise ContractError(f'{label} keys invalid (missing={missing}, extra={extra})')


def _utc_timestamp(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z', value):
        raise ContractError(f'{label} must be a UTC ISO 8601 timestamp ending with Z')
    try:
        datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ContractError(f'{label} is not a valid calendar timestamp') from exc


def _uuid(value):
    if not isinstance(value, str):
        raise ContractError('payload.event_id must be a UUID string')
    try:
        UUID(value)
    except (ValueError, AttributeError) as exc:
        raise ContractError('payload.event_id is not a valid UUID') from exc


def _state_value(rule, value, choices):
    if rule == 'boolean':
        return type(value) is bool
    if rule == 'enum':
        return isinstance(value, str) and value in choices
    if rule == 'number':
        return type(value) in (int, float) and math.isfinite(value)
    if rule == 'nonnegative_integer':
        return type(value) is int and value >= 0
    return False


def validate_envelope(envelope):
    """Validate the proposed room-111 envelope; return a compact receipt summary."""
    _object(envelope, 'envelope')
    _keys(envelope, {'topic', 'payload', 'edge_received_time', 'mqtt_retained'}, 'envelope')
    topic = envelope['topic']
    if not isinstance(topic, str) or not topic.startswith(PREFIX):
        raise ContractError('topic must begin with campus/rooms/111/')
    suffix = topic[len(PREFIX):]
    if suffix not in STATE_RULES and suffix != EVENT_TOPIC:
        raise ContractError('topic is not in the ten-topic contract')
    if type(envelope['mqtt_retained']) is not bool:
        raise ContractError('mqtt_retained must be boolean')
    _utc_timestamp(envelope['edge_received_time'], 'edge_received_time')

    payload = envelope['payload']
    _object(payload, 'payload')
    fields = {'event_id', 'event_time', 'room_id', 'source_id', 'sequence'}
    fields |= {'event_type', 'details'} if suffix == EVENT_TOPIC else {'value'}
    _keys(payload, fields, 'payload')
    _uuid(payload['event_id'])
    _utc_timestamp(payload['event_time'], 'event_time')
    if payload['room_id'] != ROOM_ID or type(payload['room_id']) is not str:
        raise ContractError('payload.room_id must match the MQTT topic room')
    if not isinstance(payload['source_id'], str) or not payload['source_id'].strip():
        raise ContractError('payload.source_id must be a nonempty string')
    if type(payload['sequence']) is not int or payload['sequence'] < 0:
        raise ContractError('payload.sequence must be a nonnegative integer')

    if suffix == EVENT_TOPIC:
        if payload['event_type'] not in ALLOWED_EVENT_TYPES:
            raise ContractError('payload.event_type is not a proposed v1 event type')
        _object(payload['details'], 'payload.details')
        if payload['event_type'] in ('ALARM_ACTIVATED', 'ALARM_CLEARED'):
            details = payload['details']
            if details.get('window') not in ('OPEN', 'CLOSED') or type(details.get('room_in_use')) is not bool or details.get('alarm') != ('ON' if payload['event_type'] == 'ALARM_ACTIVATED' else 'OFF'):
                raise ContractError('payload.details is invalid for alarm event')
        else:
            details = payload['details']
            if details.get('reason') != 'WINDOW_OPEN_UNOCCUPIED' or details.get('window') != 'OPEN' or details.get('room_in_use') is not False:
                raise ContractError('payload.details is invalid for staff notification')
    else:
        rule, choices = STATE_RULES[suffix]
        if not _state_value(rule, payload['value'], choices):
            raise ContractError(f'payload.value is invalid for {suffix}')

    return {'event_id': payload['event_id'], 'room_id': ROOM_ID, 'topic': topic}
