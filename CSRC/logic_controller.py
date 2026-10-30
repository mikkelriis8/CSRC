from __future__ import annotations

import logging
import os
from typing import Optional

from CSRC.mqtt_client import MQTTClient, MQTTMessageHandler

LOGGER = logging.getLogger(__name__)


class LogicController:
    DEFAULT_MQTT_BROKER_HOST = "localhost"
    DEFAULT_MQTT_BROKER_PORT = 1883

    def __init__(self, mqtt_host: Optional[str] = None, mqtt_port: Optional[int] = None):
        self.__mqtt_host = mqtt_host or os.getenv("MQTT_BROKER_HOST", self.DEFAULT_MQTT_BROKER_HOST)
        self.__mqtt_port = mqtt_port or int(os.getenv("MQTT_BROKER_PORT", str(self.DEFAULT_MQTT_BROKER_PORT)))
        
        self.__mqtt_client = MQTTClient(host=self.__mqtt_host, port=self.__mqtt_port, on_message_clbk=self.__mqtt_event_received)


    def start(self):
        self.__mqtt_client.connect()

        
    def stop(self):
        self.__mqtt_client.disconnect()


    def __mqtt_event_received(self, message: MQTTMessageHandler):
        if not message:
            return

        LOGGER.info("MQTT message received: topic=%s payload=%r", message.topic, message.payload,)
