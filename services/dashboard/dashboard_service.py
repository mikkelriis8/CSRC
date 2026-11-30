from __future__ import annotations

import logging
import os
from typing import Optional

from CSRC import topics
from CSRC.mqtt_client import MQTTClient, MQTTMessageHandler
from services.dashboard.digital_twin import RoomTwin
from services.dashboard.digital_twin_store import DigitalTwinStore


LOGGER = logging.getLogger(__name__)


class DashboardService:
    DEFAULT_MQTT_BROKER_HOST = "localhost"
    DEFAULT_MQTT_BROKER_PORT = 1883

    def __init__(self, store: DigitalTwinStore, mqtt_host: Optional[str] = None, mqtt_port: Optional[int] = None) -> None:
        self.__store = store

        self.__mqtt_host = mqtt_host or os.environ.get("MQTT_BROKER_HOST", self.DEFAULT_MQTT_BROKER_HOST)
        self.__mqtt_port = mqtt_port or int(os.environ.get("MQTT_BROKER_PORT", self.DEFAULT_MQTT_BROKER_PORT))

        self.__mqtt_client = MQTTClient(host=self.__mqtt_host, port=self.__mqtt_port, on_message_clbk=self.__mqtt_event_received, topics=[topics.room_state_subscription()])


    def start(self) -> None:
        self.__mqtt_client.connect()


    def stop(self) -> None:
        self.__mqtt_client.disconnect()


    def __mqtt_event_received(self, message: MQTTMessageHandler) -> None:
        room_id = topics.parse_room_state_topic(message.topic)

        if room_id is None:
            LOGGER.debug("Ignoring unsupported dashboard topic: %s", message.topic)
            return

        if not isinstance(message.json, dict):
            LOGGER.warning("Ignoring invalid room state payload on %s", message.topic)
            return

        try:
            twin = RoomTwin.from_payload(room_id=room_id, payload=message.json)
        except ValueError as e:
            LOGGER.warning("Ignoring invalid room state on %s: %s", message.topic, e)
            return

        self.__store.update(twin)

        LOGGER.info("Updated digital twin for room %s", room_id)
