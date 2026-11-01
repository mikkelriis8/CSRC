from __future__ import annotations

import logging
import os
import time
from threading import Event
from typing import Optional

from CSRC import topics
from CSRC.mqtt_client import MQTTClient

from services.sensor_simulator.scenarios import build_scenario

LOGGER = logging.getLogger(__name__)


class SensorSimulator:
    DEFAULT_MQTT_BROKER_HOST = "localhost"
    DEFAULT_MQTT_BROKER_PORT = 1883
    DEFAULT_ROOM_ID = "111"
    DEFAULT_SCENARIO = "window_left_open"
    DEFAULT_STEP_DELAY_SECONDS = 1.0
    DEFAULT_RETURN_DELAY_SECONDS = 10.0
    DEFAULT_CONNECTION_TIMEOUT_SECONDS = 5.0

    def __init__(
        self,
        mqtt_host: Optional[str] = None,
        mqtt_port: Optional[int] = None,
        room_id: Optional[str] = None,
        scenario_name: Optional[str] = None,
        step_delay_seconds: Optional[float] = None,
        return_delay_seconds: Optional[float] = None,
    ) -> None:
        self.__room_id = room_id or os.getenv("SIMULATOR_ROOM_ID", self.DEFAULT_ROOM_ID)
        self.__scenario_name = scenario_name or os.getenv("SIMULATOR_SCENARIO", self.DEFAULT_SCENARIO)
        
        self.__step_delay_seconds = (
            step_delay_seconds
            if step_delay_seconds is not None
            else float(os.getenv("SIMULATOR_STEP_DELAY_SECONDS", str(self.DEFAULT_STEP_DELAY_SECONDS)))
        )
        self.__return_delay_seconds = (
            return_delay_seconds
            if return_delay_seconds is not None
            else float(os.getenv("SIMULATOR_RETURN_DELAY_SECONDS", str(self.DEFAULT_RETURN_DELAY_SECONDS)))
        )
        
        host = mqtt_host or os.getenv("MQTT_BROKER_HOST", self.DEFAULT_MQTT_BROKER_HOST)
        port = mqtt_port or int(os.getenv("MQTT_BROKER_PORT", str(self.DEFAULT_MQTT_BROKER_PORT)))
        self.__mqtt_client = MQTTClient(host=host, port=port, on_message_clbk=lambda _message: None, topics=[])

    def start(self) -> None:
        self.__mqtt_client.connect()

    def stop(self) -> None:
        self.__mqtt_client.disconnect()

    def run(self, stop_event: Event) -> None:
        self.__wait_until_connected(stop_event)
        
        scenario = build_scenario(self.__scenario_name, step_delay_seconds=self.__step_delay_seconds, return_delay_seconds=self.__return_delay_seconds)
        
        LOGGER.info("Running simulator scenario '%s' for room %s", self.__scenario_name, self.__room_id)

        for step in scenario:
            if stop_event.wait(step.delay_before_seconds):
                return
            
            topic = topics.sensor_topic(self.__room_id, step.sensor)
            self.__mqtt_client.publish(topic, {"value": step.value}, qos=1, retain=True)
            
            LOGGER.info("Simulated sensor reading: room=%s sensor=%s value=%s", self.__room_id, step.sensor, step.value,)

        LOGGER.info("Simulator scenario '%s' completed; service remains running", self.__scenario_name)

    def __wait_until_connected(self, stop_event: Event) -> None:
        timeout = float(os.getenv("SIMULATOR_CONNECTION_TIMEOUT_SECONDS", str(self.DEFAULT_CONNECTION_TIMEOUT_SECONDS)))
        deadline = time.monotonic() + timeout
        
        while not self.__mqtt_client.connected:
            if stop_event.wait(0.05):
                return
            
            if time.monotonic() >= deadline:
                raise RuntimeError(f"Sensor Simulator could not connect to MQTT broker within {timeout:.1f} seconds")
