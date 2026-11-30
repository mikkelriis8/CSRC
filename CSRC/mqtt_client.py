from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from queue import Queue, Empty
from threading import Thread, Event
from typing import Callable, List, Optional, Any

import paho.mqtt.client as mqtt
from paho.mqtt.client import MQTTMessage

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class MQTTMessageHandler:
    topic: str
    payload: str
    retained: bool = False
    json: Any = field(init=False, default=None)

    def __post_init__(self) -> None:
        try:
            self.json = json.loads(self.payload)
        except (json.JSONDecodeError, TypeError):
            self.json = None


class MQTTClient:
    DEFAULT_ROOT_TOPIC = "CSRC/#"

    def __init__(self,
                 host: str,
                 on_message_clbk: Callable[[MQTTMessageHandler], None],
                 port: int = 1883,
                 topics: Optional[list[str]] = None,
                 *, subscription_qos: int = 0):

        self.__subscription_qos = subscription_qos
        self.__host = host
        self.__port = port
        self.__on_message_clbk = on_message_clbk

        root_topic = os.getenv("MQTT_ROOT_TOPIC", self.DEFAULT_ROOT_TOPIC)
        self.__topics = list(topics) if topics is not None else [root_topic]

        self.__client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                                    reconnect_on_failure=True)
        self.__client.on_connect = self.__on_connect
        self.__client.on_disconnect = self.__on_disconnect
        self.__client.on_message = self.__on_message
        self.__client.reconnect_delay_set(min_delay=1, max_delay=30)

        self.__connected = Event()
        self.__stop_worker = Event()
        self.__events_queue: Queue[MQTTMessage] = Queue()
        self.__subscriber_thread = Thread(target=self.__worker, name="mqtt-message-worker", daemon=True)

    @property
    def connected(self) -> bool:
        return self.__connected.is_set()

    def connect(self) -> None:
        if self.connected:
            return

        if not self.__subscriber_thread.is_alive():
            self.__subscriber_thread.start()

        LOGGER.info("Connecting to MQTT broker at %s:%s", self.__host, self.__port)
        self.__client.connect(self.__host, self.__port, keepalive=60)
        self.__client.loop_start()

    def disconnect(self) -> None:
        self.__stop_worker.set()

        if self.connected:
            self.__client.disconnect()

        self.__client.loop_stop()
        self.__connected.clear()

        if self.__subscriber_thread.is_alive():
            self.__subscriber_thread.join(timeout=2)

    def publish(self, topic: str, payload: str | bytes | dict[str, Any] | list[Any], *, qos: int = 0, retain: bool = False,) -> None:
        if isinstance(payload, (dict, list)):
            payload = json.dumps(payload)

        result = self.__client.publish(topic=topic, payload=payload, qos=qos, retain=retain,)

        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            LOGGER.warning("MQTT publish failed: topic=%s reason_code=%s", topic, result.rc,)


    def __on_connect(self, client: mqtt.Client, userdata: Any, connect_flags: mqtt.ConnectFlags, reason_code: mqtt.ReasonCode, properties: Optional[mqtt.Properties],) -> None:
        if reason_code.is_failure:
            LOGGER.error("MQTT connection failed: %s", reason_code)
            self.__connected.clear()
            return

        self.__connected.set()

        for topic in self.__topics:
            client.subscribe(topic, qos=self.__subscription_qos)

        LOGGER.info("Connected to MQTT broker %s:%s; subscribed to %s", self.__host, self.__port, ", ".join(self.__topics),)


    def __on_disconnect(self, client: mqtt.Client, userdata: Any, disconnect_flags: mqtt.DisconnectFlags, reason_code: mqtt.ReasonCode, properties: Optional[mqtt.Properties],) -> None:
        self.__connected.clear()

        if self.__stop_worker.is_set():
            LOGGER.info("Disconnected from MQTT broker")
        else:
            LOGGER.warning("MQTT connection lost (%s). The client will try to reconnect.", reason_code,)


    def __on_message(self, client: mqtt.Client, userdata: Any, msg: MQTTMessage,) -> None:
        self.__events_queue.put(msg)


    def __worker(self) -> None:
        while not self.__stop_worker.is_set():
            try:
                message = self.__events_queue.get(timeout=0.5)
            except Empty:
                continue

            try:
                decoded_payload = message.payload.decode("utf-8")
                self.__on_message_clbk(MQTTMessageHandler(topic=message.topic, payload=decoded_payload, retained=bool(message.retain)))
            except UnicodeDecodeError:
                LOGGER.warning("Ignoring non-UTF-8 MQTT payload on topic %s", message.topic,)
            except Exception:
                LOGGER.exception("Unhandled error while processing MQTT message on topic %s", message.topic,)
            finally:
                self.__events_queue.task_done()
