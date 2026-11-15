from __future__ import annotations

import logging
import os
import uuid
from dataclasses import asdict
from typing import Optional

from CSRC import topics
from CSRC.notification.notification_topics import production_notification_topic
from CSRC.mqtt_client import MQTTClient, MQTTMessageHandler
from CSRC.room.room_controller import AlertAction, HVACAction, LightAction, NotificationAction, RoomController
from CSRC.room.room_manager import RoomManager
from CSRC.scheduler import Scheduler

LOGGER = logging.getLogger(__name__)


class LogicController:
    DEFAULT_MQTT_BROKER_HOST = "localhost"
    DEFAULT_MQTT_BROKER_PORT = 1883
    DEFAULT_ALERT_DELAY_SECONDS = 300.0
    DEFAULT_MOTION_HOLD_SECONDS = 300.0
    DEFAULT_NOTIFICATION_DELAY_SECONDS = 600.0
    DEFAULT_EVALUATION_INTERVAL_SECONDS = 1.0

    DEFAULT_HVAC_MIN_TEMPERATURE_C = 20.0
    DEFAULT_HVAC_MAX_TEMPERATURE_C = 24.0
    DEFAULT_HVAC_CO2_THRESHOLD_PPM = 1000.0
    DEFAULT_POWER_THRESHOLD_W = 1000.0
    DEFAULT_LIGHT_DELAY_SECONDS = 300.0

    def __init__(
        self,
        mqtt_host: Optional[str] = None,
        mqtt_port: Optional[int] = None,
        alert_delay_seconds: Optional[float] = None,
        motion_hold_seconds: Optional[float] = None,
        notification_delay_seconds: Optional[float] = None,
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
        self.__notification_delay_seconds = (
            notification_delay_seconds
            if notification_delay_seconds is not None
            else float(os.getenv("NOTIFICATION_DELAY_SECONDS", str(self.DEFAULT_NOTIFICATION_DELAY_SECONDS)))
        )
        self.__evaluation_interval_seconds = (
            evaluation_interval_seconds
            if evaluation_interval_seconds is not None
            else float(os.getenv("EVALUATION_INTERVAL_SECONDS", str(self.DEFAULT_EVALUATION_INTERVAL_SECONDS)))
        )

        self.__mqtt_client = MQTTClient(host=self.__mqtt_host, port=self.__mqtt_port, on_message_clbk=self.__mqtt_event_received)

        self.__room_manager = RoomManager(
            alert_delay_seconds=self.__alert_delay_seconds,
            motion_hold_seconds=self.__motion_hold_seconds,
            notification_delay_seconds=self.__notification_delay_seconds,
            hvac_min_temperature_c=float(os.getenv("HVAC_MIN_TEMPERATURE_C", str(self.DEFAULT_HVAC_MIN_TEMPERATURE_C))),
            hvac_max_temperature_c=float(os.getenv("HVAC_MAX_TEMPERATURE_C", str(self.DEFAULT_HVAC_MAX_TEMPERATURE_C))),
            hvac_co2_threshold_ppm=float(os.getenv("HVAC_CO2_THRESHOLD_PPM", str(self.DEFAULT_HVAC_CO2_THRESHOLD_PPM))),
            power_threshold_w=float(os.getenv("POWER_THRESHOLD_W", str(self.DEFAULT_POWER_THRESHOLD_W))),
            light_delay_seconds=float(os.getenv("LIGHT_DELAY_SECONDS", str(self.DEFAULT_LIGHT_DELAY_SECONDS))),
        )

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

        room = self.__room_manager.get_or_create(sensor_topic.room_id)
        alert_actions: list[AlertAction] = []

        if sensor_topic.sensor in topics.BOOLEAN_SENSORS:
            value = self.__extract_boolean_value(message)
            if value is None:
                self.__log_invalid_payload(message)
                return

            if sensor_topic.sensor == topics.WINDOW_SENSOR:
                alert_actions = room.update_window(value)
                LOGGER.info("Room %s window_open=%s", room.room_id, value)

            elif sensor_topic.sensor == topics.OCCUPANCY_SENSOR:
                alert_actions = room.update_occupancy(value)
                LOGGER.info("Room %s occupied=%s", room.room_id, value)

            elif sensor_topic.sensor == topics.MOTION_SENSOR:
                alert_actions = room.update_motion(value)
                LOGGER.info("Room %s motion_detected=%s", room.room_id, value)

        elif sensor_topic.sensor in topics.NUMERIC_SENSORS:
            value = self.__extract_numeric_value(message)
            if value is None:
                self.__log_invalid_payload(message)
                return

            if sensor_topic.sensor == topics.TEMPERATURE_SENSOR:
                room.update_temperature(value)
                LOGGER.info("Room %s temperature_c=%.1f", room.room_id, value)

            elif sensor_topic.sensor == topics.CO2_SENSOR:
                try:
                    room.update_co2(value)
                except ValueError:
                    self.__log_invalid_payload(message)
                    return
                LOGGER.info("Room %s co2_ppm=%.1f", room.room_id, value)

            elif sensor_topic.sensor == topics.POWER_SENSOR:
                try:
                    room.update_power(value)
                except ValueError:
                    self.__log_invalid_payload(message)
                    return
                LOGGER.info("Room %s power_w=%.1f", room.room_id, value)

        self.__publish_alert_actions(room, alert_actions)

        hvac_action = room.evaluate_hvac()
        self.__publish_hvac_action(room, hvac_action)
        self.__publish_power_decision(room, room.evaluate_power())
        self.__publish_light_action(room, room.evaluate_light())
        self.__publish_notification_action(room, room.evaluate_notification())

        self.__publish_room_state(room)


    def __evaluate_rooms(self):
        for room in self.__room_manager.get_all():
            before_state = room.snapshot()

            alert_actions = room.tick()
            hvac_action = room.evaluate_hvac()
            power_action = room.evaluate_power()
            light_action = room.evaluate_light()
            notification_action = room.evaluate_notification()

            after_state = room.snapshot()

            self.__publish_alert_actions(room, alert_actions)
            self.__publish_hvac_action(room, hvac_action)
            self.__publish_power_decision(room, power_action)
            self.__publish_light_action(room, light_action)
            self.__publish_notification_action(room, notification_action)

            if after_state != before_state:
                self.__publish_room_state(room)


    @staticmethod
    def __extract_boolean_value(message: MQTTMessageHandler) -> bool | None:
        if not isinstance(message.json, dict):
            return None

        value = message.json.get("value")
        return value if isinstance(value, bool) else None


    @staticmethod
    def __extract_numeric_value(message: MQTTMessageHandler) -> float | None:
        if not isinstance(message.json, dict):
            return None

        value = message.json.get("value")

        if isinstance(value, bool):
            return None

        if not isinstance(value, (int, float)):
            return None

        return float(value)


    @staticmethod
    def __log_invalid_payload(message: MQTTMessageHandler) -> None:
        LOGGER.warning("Ignoring invalid payload on %s: %r", message.topic, message.payload)


    def __publish_alert_actions(self, room: RoomController, actions: list[AlertAction]) -> None:
        for action in actions:
            self.__mqtt_client.publish(
                topics.alert_command_topic(room.room_id),
                {
                    "active": action.active,
                    "reason": action.reason
                },
                qos=1,
                retain=True
            )
            log = LOGGER.warning if action.active else LOGGER.info
            log("Room %s alert_active=%s reason=%s", room.room_id, action.active, action.reason)


    def __publish_hvac_action(self, room: RoomController, action: HVACAction | None) -> None:
        if action is None:
            return

        self.__mqtt_client.publish(
            topics.hvac_command_topic(room.room_id),
            {
                "mode": action.mode,
                "reason": action.reason
            },
            qos=1,
            retain=True
        )
        LOGGER.info("Room %s hvac_mode=%s reason=%s", room.room_id, action.mode, action.reason)


    @staticmethod
    def __publish_power_decision(room: RoomController, action) -> None:
        if action is not None:
            LOGGER.info("Room %s power_mode=%s reason=%s", room.room_id, action.mode, action.reason)


    def __publish_light_action(self, room: RoomController, action: LightAction | None) -> None:
        if action is None:
            return
        self.__mqtt_client.publish(
            topics.light_command_topic(room.room_id),
            {"on": action.on, "reason": action.reason},
            qos=1, retain=True,
        )
        LOGGER.info("Room %s light_on=%s reason=%s", room.room_id, action.on, action.reason)


    def __publish_notification_action(self, room: RoomController, action: NotificationAction | None) -> None:
        if action is None:
            return

        event_id = uuid.uuid4().hex
        self.__mqtt_client.publish(
            production_notification_topic(room.room_id),
            {
                "event_id": event_id,
                "room_id": room.room_id,
                "notification_type": action.notification_type,
                "reason": action.reason,
                "lab": False,
            },
            qos=1,
            retain=False,
        )
        LOGGER.warning("Room %s notification escalation requested (event_id=%s)", room.room_id, event_id)


    def __publish_room_state(self, room: RoomController):
        self.__mqtt_client.publish(
            topics.room_state_topic(room.room_id),
            asdict(room.snapshot()),
            qos=1,
            retain=True
        )
