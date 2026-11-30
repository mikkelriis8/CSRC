from __future__ import annotations

import logging
import os
import sqlite3

from CSRC.mqtt_client import MQTTClient, MQTTMessageHandler
from services.cloud_uploader.data_adapter import adapt_message, subscriptions
from services.cloud_uploader.sqlite_buffer import SQLiteBuffer

LOGGER = logging.getLogger(__name__)


class CloudConsumer:
    def __init__(self, buffer: SQLiteBuffer) -> None:
        self.__buffer = buffer
        self.__mqtt_client = MQTTClient(
            host=os.getenv("MQTT_BROKER_HOST", "localhost"),
            port=int(os.getenv("MQTT_BROKER_PORT", "1883")),
            topics=subscriptions(), subscription_qos=1,
            on_message_clbk=self.__mqtt_event_received,
        )

    def start(self) -> None:
        self.__buffer.initialize()
        self.__mqtt_client.connect()

    def stop(self) -> None:
        self.__mqtt_client.disconnect()

    def __mqtt_event_received(self, message: MQTTMessageHandler) -> None:
        try:
            states = adapt_message(message.topic, message.json)
            count = self.__buffer.enqueue(message.topic, message.payload, message.retained, states)
        except (ValueError, TypeError, OverflowError, sqlite3.Error):
            LOGGER.exception("Unable to buffer MQTT message on %s", message.topic)
            return
        if count:
            LOGGER.info("Buffered %s cloud event(s) from %s", count, message.topic)
