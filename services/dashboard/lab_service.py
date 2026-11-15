from __future__ import annotations

import logging
import math
import os
import time
import uuid
from typing import Any, Optional

from CSRC import topics
from CSRC.lab import lab_topics
from CSRC.lab.lab_config import LabConfig
from CSRC.mqtt_client import MQTTClient, MQTTMessageHandler
from services.dashboard.digital_twin import RoomTwin
from services.dashboard.lab_store import LabEvent, LabStore


LOGGER = logging.getLogger(__name__)


class LabService:
    DEFAULT_MQTT_BROKER_HOST = "localhost"
    DEFAULT_MQTT_BROKER_PORT = 1883
    ROOM_ID = "LAB-1"

    def __init__(self, store: LabStore, mqtt_host: Optional[str] = None, mqtt_port: Optional[int] = None) -> None:
        self.__store = store

        self.__mqtt_host = mqtt_host or os.getenv("MQTT_BROKER_HOST", self.DEFAULT_MQTT_BROKER_HOST)
        self.__mqtt_port = (
            mqtt_port
            if mqtt_port is not None
            else int(os.getenv("MQTT_BROKER_PORT", str(self.DEFAULT_MQTT_BROKER_PORT)))
        )

        self.__mqtt_client = MQTTClient(
            host=self.__mqtt_host,
            port=self.__mqtt_port,
            on_message_clbk=self.__mqtt_event_received,
            topics=[
                lab_topics.lab_state_subscription(),
                lab_topics.lab_event_subscription(),
            ],
        )


    def start(self) -> None:
        self.__mqtt_client.connect()


    def stop(self) -> None:
        self.__mqtt_client.disconnect()


    def create_session(self, config: LabConfig) -> str:
        session_id = uuid.uuid4().hex[:8]

        self.__store.create(session_id, self.ROOM_ID, config,)
        self.__store.add_event(session_id, LabEvent(timestamp=time.time(), type="session", message="Lab session requested"))

        self.__mqtt_client.publish(
            lab_topics.lab_control_topic(session_id, "create"),
            {"config": config.as_dict()},
            qos=1,
            retain=False
        )

        return session_id


    def delete_session(self, session_id: str) -> None:
        self.__require_session(session_id)

        self.__mqtt_client.publish(
            lab_topics.lab_control_topic(session_id, "delete"),
            {},
            qos=1,
            retain=False
        )
        self.__store.remove(session_id)


    def reset_session(self, session_id: str, config: LabConfig) -> None:
        self.__require_session(session_id)

        self.__mqtt_client.publish(
            lab_topics.lab_control_topic(session_id, "reset"),
            {"config": config.as_dict()},
            qos=1,
            retain=False
        )


    def send_sensor(self, session_id: str, sensor: str, value: Any) -> None:
        self.__require_session(session_id)

        if sensor not in topics.SUPPORTED_SENSORS:
            raise ValueError(f"Unsupported sensor: {sensor}")

        if sensor in topics.BOOLEAN_SENSORS:
            if not isinstance(value, bool):
                raise ValueError(f"{sensor} requires a boolean value")
        elif sensor in topics.NUMERIC_SENSORS:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"{sensor} requires a finite numeric value")
            if sensor == topics.POWER_SENSOR and value < 0:
                raise ValueError("power requires a non-negative number of watts")

        self.__mqtt_client.publish(
            lab_topics.lab_sensor_topic(session_id, self.ROOM_ID, sensor),
            {"value": value},
            qos=1,
            retain=False,
        )


    def start_scenario(self, session_id: str, name: str, *, step_delay_seconds: float, return_delay_seconds: float) -> None:
        self.__require_session(session_id)

        self.__mqtt_client.publish(
            lab_topics.lab_control_topic(session_id, "scenario"),
            {
                "action": "start",
                "name": name,
                "step_delay_seconds": step_delay_seconds,
                "return_delay_seconds": return_delay_seconds,
            },
            qos=1,
            retain=False,
        )


    def stop_scenario(self, session_id: str) -> None:
        self.__require_session(session_id)

        self.__mqtt_client.publish(
            lab_topics.lab_control_topic(session_id, "scenario"),
            {"action": "stop"},
            qos=1,
            retain=False,
        )


    def __mqtt_event_received(self, message: MQTTMessageHandler) -> None:
        state_topic = lab_topics.parse_lab_state_topic(message.topic)
        if state_topic is not None:
            self.__handle_state(state_topic.session_id, state_topic.room_id, message)
            return

        session_id = lab_topics.parse_lab_event_topic(message.topic)
        if session_id is not None:
            self.__handle_event(session_id, message)


    def __handle_state(self, session_id: str, room_id: str, message: MQTTMessageHandler) -> None:
        if not self.__store.exists(session_id):
            return

        if not isinstance(message.json, dict):
            LOGGER.warning("Ignoring invalid Lab room state payload on %s", message.topic)
            return

        try:
            twin = RoomTwin.from_payload(room_id=room_id, payload=message.json)
        except ValueError as exc:
            LOGGER.warning("Ignoring invalid Lab room state on %s: %s", message.topic, exc)
            return

        self.__store.update_twin(session_id, twin)
        LOGGER.info("Updated Lab digital twin for session %s", session_id)


    def __handle_event(self, session_id: str, message: MQTTMessageHandler) -> None:
        if not self.__store.exists(session_id):
            return

        if not isinstance(message.json, dict):
            return

        timestamp = message.json.get("timestamp", time.time())
        if isinstance(timestamp, bool) or not isinstance(timestamp, (int, float)):
            timestamp = time.time()

        event_type = message.json.get("type", "event")
        text = message.json.get("message", "Lab event")

        if not isinstance(event_type, str):
            event_type = "event"
        if not isinstance(text, str):
            text = "Lab event"

        metadata = {
            key: value
            for key, value in message.json.items()
            if key not in {"timestamp", "type", "message"}
        }

        self.__store.add_event(session_id, LabEvent(timestamp=float(timestamp), type=event_type, message=text, metadata=metadata))


    def __require_session(self, session_id: str) -> None:
        if not self.__store.exists(session_id):
            raise KeyError("Lab session does not exist")
