from __future__ import annotations

import logging
import os
from dataclasses import asdict
from typing import Optional

from CSRC import topics
from CSRC.mqtt_client import MQTTClient, MQTTMessageHandler
from CSRC.room.room_controller import AlertAction, RoomController
from CSRC.room.room_manager import RoomManager
from CSRC.scheduler import Scheduler

LOGGER = logging.getLogger(__name__)


class LogicController:
    DEFAULT_MQTT_BROKER_HOST = "localhost"
    DEFAULT_MQTT_BROKER_PORT = 1883
    DEFAULT_ALERT_DELAY_SECONDS = 300.0
    DEFAULT_MOTION_HOLD_SECONDS = 300.0
    DEFAULT_EVALUATION_INTERVAL_SECONDS = 1.0

    def __init__(
        self,
        mqtt_host: Optional[str] = None,
        mqtt_port: Optional[int] = None,
        alert_delay_seconds: Optional[float] = None,
        motion_hold_seconds: Optional[float] = None,
        evaluation_interval_seconds: Optional[float] = None,
    ) -> None:
        self.__mqtt_host = mqtt_host or os.getenv("MQTT_BROKER_HOST", self.DEFAULT_MQTT_BROKER_HOST)
        self.__mqtt_port = mqtt_port or int(os.getenv("MQTT_BROKER_PORT", str(self.DEFAULT_MQTT_BROKER_PORT)))
        
        self.__alert_delay_seconds = (
            alert_delay_seconds
            if alert_delay_seconds is not None
            else float(os.getenv("ALERT_DELAY_SECONDS", str(self.DEFAULT_ALERT_DELAY_SECONDS)))
        )
        self.__motion_hold_seconds = (
            motion_hold_seconds
            if motion_hold_seconds is not None
            else float(os.getenv("MOTION_HOLD_SECONDS", str(self.DEFAULT_MOTION_HOLD_SECONDS)))
        )
        self.__evaluation_interval_seconds = (
            evaluation_interval_seconds
            if evaluation_interval_seconds is not None
            else float(os.getenv("EVALUATION_INTERVAL_SECONDS", str(self.DEFAULT_EVALUATION_INTERVAL_SECONDS)))
        )
        
        self.__mqtt_client = MQTTClient(host=self.__mqtt_host, port=self.__mqtt_port, on_message_clbk=self.__mqtt_event_received)
        
        self.__room_manager = RoomManager(alert_delay_seconds=self.__alert_delay_seconds, motion_hold_seconds=self.__motion_hold_seconds)
        self.__scheduler = Scheduler(interval_seconds=self.__evaluation_interval_seconds, callback=self.__evaluate_rooms, name="room-evaluation")


    def start(self):
        self.__mqtt_client.connect()
        self.__scheduler.start()


    def stop(self):
        self.__scheduler.stop()
        self.__mqtt_client.disconnect()


    def __mqtt_event_received(self, message: MQTTMessageHandler):
        sensor_topic = topics.parse_sensor_topic(message.topic)
        
        if sensor_topic is None:
            LOGGER.debug("Ignoring unsupported MQTT topic: %s", message.topic)
            return
        
        value = self.__extract_boolean_value(message)
        
        if value is None:
            LOGGER.warning('Ignoring invalid payload on %s. Expected JSON: {"value": true|false}', message.topic)
            return

        room = self.__room_manager.get_or_create(sensor_topic.room_id)

        if sensor_topic.sensor == topics.WINDOW_SENSOR:
            actions = room.update_window(value)
            LOGGER.info("Room %s window_open=%s", room.room_id, value)

        elif sensor_topic.sensor == topics.OCCUPANCY_SENSOR:
            actions = room.update_occupancy(value)
            LOGGER.info("Room %s occupied=%s", room.room_id, value)

        elif sensor_topic.sensor == topics.MOTION_SENSOR:
            actions = room.update_motion(value)
            LOGGER.info("Room %s motion_detected=%s", room.room_id, value)

        else:
            return
        
        self.__publish_actions(room, actions)
        self.__publish_room_state(room)


    def __evaluate_rooms(self):
        for room in self.__room_manager.get_all():
            before_state = room.snapshot()
            actions = room.tick()
            after_state = room.snapshot()
            
            if actions:
                self.__publish_actions(room, actions)
                
            if actions or before_state != after_state:
                self.__publish_room_state(room)


    @staticmethod
    def __extract_boolean_value(message: MQTTMessageHandler) -> bool | None:
        if not isinstance(message.json, dict):
            return None
        
        value = message.json.get("value")
        return value if isinstance(value, bool) else None


    def __publish_actions(self, room: RoomController, actions: list[AlertAction]):
        for action in actions:
            self.__mqtt_client.publish(topics.alert_command_topic(room.room_id), {"active": action.active, "reason": action.reason}, qos=1, retain=True)
            log = LOGGER.warning if action.active else LOGGER.info
            log("Room %s alert_active=%s reason=%s", room.room_id, action.active, action.reason)


    def __publish_room_state(self, room: RoomController):
        self.__mqtt_client.publish(topics.room_state_topic(room.room_id), asdict(room.snapshot()), qos=1, retain=True)
