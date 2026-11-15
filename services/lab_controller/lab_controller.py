from __future__ import annotations

import logging
import os
import time
import uuid
from dataclasses import asdict, dataclass
from threading import Event, Lock, Thread, current_thread
from typing import Any, Optional

from CSRC.lab import lab_topics
from CSRC.lab.lab_config import LabConfig
from CSRC.mqtt_client import MQTTClient, MQTTMessageHandler
from CSRC.notification.notification_topics import lab_notification_topic
from CSRC.scheduler import Scheduler
from services.sensor_simulator.scenarios import build_scenario
from services.lab_controller.lab_session import LabEvaluation, LabSession


LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class ScenarioRun:
    name: str
    stop_event: Event
    thread: Thread


class LabController:
    DEFAULT_MQTT_BROKER_HOST = "localhost"
    DEFAULT_MQTT_BROKER_PORT = 1883
    DEFAULT_EVALUATION_INTERVAL_SECONDS = 0.25

    def __init__(self, mqtt_host: Optional[str] = None, mqtt_port: Optional[int] = None, evaluation_interval_seconds: Optional[float] = None,) -> None:
        self.__mqtt_host = mqtt_host or os.getenv("MQTT_BROKER_HOST", self.DEFAULT_MQTT_BROKER_HOST,)
        self.__mqtt_port = (
            mqtt_port
            if mqtt_port is not None
            else int(os.getenv("MQTT_BROKER_PORT", str(self.DEFAULT_MQTT_BROKER_PORT)))
        )
        self.__evaluation_interval_seconds = (
            evaluation_interval_seconds
            if evaluation_interval_seconds is not None
            else float(os.getenv("LAB_EVALUATION_INTERVAL_SECONDS", str(self.DEFAULT_EVALUATION_INTERVAL_SECONDS)))
        )

        self.__mqtt_client = MQTTClient(
            host=self.__mqtt_host,
            port=self.__mqtt_port,
            on_message_clbk=self.__mqtt_event_received,
            topics=[
                lab_topics.lab_control_subscription(),
                lab_topics.lab_sensor_subscription(),
            ],
        )

        self.__scheduler = Scheduler(interval_seconds=self.__evaluation_interval_seconds, callback=self.__evaluate_sessions, name="lab-room-evaluation")

        self.__sessions: dict[str, LabSession] = {}
        self.__scenario_runs: dict[str, ScenarioRun] = {}
        self.__lock = Lock()


    def start(self) -> None:
        self.__mqtt_client.connect()
        self.__scheduler.start()


    def stop(self) -> None:
        self.__scheduler.stop()

        with self.__lock:
            session_ids = tuple(self.__scenario_runs)

        for session_id in session_ids:
            self.__stop_scenario(session_id, publish_event=False)

        self.__mqtt_client.disconnect()


    def __mqtt_event_received(self, message: MQTTMessageHandler) -> None:
        control_topic = lab_topics.parse_lab_control_topic(message.topic)
        if control_topic is not None:
            self.__handle_control(control_topic.session_id, control_topic.command, message.json)
            return

        sensor_topic = lab_topics.parse_lab_sensor_topic(message.topic)
        if sensor_topic is not None:
            self.__handle_sensor(sensor_topic.session_id, sensor_topic.room_id, sensor_topic.sensor, message.json)
            return

        LOGGER.debug("Ignoring unsupported Lab topic: %s", message.topic)


    def __handle_control(self, session_id: str, command: str, payload: Any) -> None:
        data = payload if isinstance(payload, dict) else {}

        try:
            if command == "create":
                self.__create_session(session_id, data)
            elif command == "reset":
                self.__reset_session(session_id, data)
            elif command == "delete":
                self.__delete_session(session_id)
            elif command == "scenario":
                self.__handle_scenario_command(session_id, data)
            else:
                LOGGER.warning("Ignoring unknown Lab command '%s' for session %s", command, session_id)
        except (ValueError, KeyError) as exc:
            LOGGER.warning("Lab command failed: session=%s command=%s error=%s", session_id, command, exc)
            self.__publish_event(session_id, "error", str(exc))


    def __create_session(self, session_id: str, payload: dict[str, Any]) -> None:
        config = LabConfig.from_payload(payload.get("config"))

        with self.__lock:
            if session_id in self.__sessions:
                raise ValueError("Lab session already exists")

            session = LabSession(session_id, config)
            self.__sessions[session_id] = session

        self.__publish_state(session)
        self.__publish_event(
            session_id,
            "session",
            "Lab session created",
            config=config.as_dict(),
            scenario_running=False,
            scenario_name=None,
        )

        LOGGER.info("Created Lab session %s", session_id)


    def __reset_session(self, session_id: str, payload: dict[str, Any]) -> None:
        self.__stop_scenario(session_id, publish_event=False)
        session = self.__require_session(session_id)

        config_payload = payload.get("config")
        config = LabConfig.from_payload(config_payload) if isinstance(config_payload, dict) else session.config

        session.reset(config)
        self.__publish_state(session)
        self.__clear_command_topics(session)
        self.__publish_event(
            session_id,
            "session",
            "Lab room reset",
            config=config.as_dict(),
            scenario_running=False,
            scenario_name=None,
        )


    def __delete_session(self, session_id: str) -> None:
        self.__stop_scenario(session_id, publish_event=False)

        with self.__lock:
            session = self.__sessions.pop(session_id, None)

        if session is None:
            raise KeyError("Lab session does not exist")

        self.__publish_event(
            session_id,
            "session",
            "Lab session deleted",
            scenario_running=False,
            scenario_name=None,
        )
        self.__clear_command_topics(session)

        LOGGER.info("Deleted Lab session %s", session_id)


    def __handle_scenario_command(self, session_id: str, payload: dict[str, Any]) -> None:
        action = payload.get("action")

        if action == "start":
            name = payload.get("name")
            if not isinstance(name, str) or not name:
                raise ValueError("Scenario name is required")

            step_delay = self.__number(payload, "step_delay_seconds", 1.0, minimum=0.0)
            return_delay = self.__number(payload, "return_delay_seconds", 10.0, minimum=0.0)

            self.__start_scenario(session_id, name, step_delay, return_delay,)
            return

        if action == "stop":
            self.__stop_scenario(session_id, publish_event=True)
            return

        raise ValueError("Scenario action must be 'start' or 'stop'")


    def __start_scenario(self, session_id: str, name: str, step_delay_seconds: float, return_delay_seconds: float) -> None:
        self.__require_session(session_id)
        scenario = build_scenario(name, step_delay_seconds=step_delay_seconds, return_delay_seconds=return_delay_seconds)

        self.__stop_scenario(session_id, publish_event=False)

        stop_event = Event()
        thread = Thread(target=self.__run_scenario, args=(session_id, name, scenario, stop_event), name=f"lab-scenario-{session_id}", daemon=True)

        with self.__lock:
            self.__scenario_runs[session_id] = ScenarioRun(name=name, stop_event=stop_event, thread=thread)

        self.__publish_event(
            session_id,
            "scenario",
            f"Scenario '{name}' started",
            scenario_running=True,
            scenario_name=name,
        )
        LOGGER.info("Lab %s scenario '%s' started", session_id, name)
        thread.start()


    def __run_scenario(self, session_id: str, name: str, scenario, stop_event: Event) -> None:
        completed = True

        for step in scenario:
            if stop_event.wait(step.delay_before_seconds):
                completed = False
                break

            try:
                self.__apply_sensor(session_id, step.sensor, step.value, source="scenario")
            except (ValueError, KeyError) as exc:
                completed = False
                self.__publish_event(session_id, "error", str(exc))
                break

        with self.__lock:
            current = self.__scenario_runs.get(session_id)
            if current is not None and current.stop_event is stop_event:
                self.__scenario_runs.pop(session_id, None)

        if completed:
            self.__publish_event(
                session_id,
                "scenario",
                f"Scenario '{name}' completed",
                scenario_running=False,
                scenario_name=name,
            )
            LOGGER.info("Lab %s scenario '%s' completed", session_id, name)

    def __stop_scenario(self, session_id: str, *, publish_event: bool) -> None:
        with self.__lock:
            run = self.__scenario_runs.pop(session_id, None)

        if run is None:
            return

        run.stop_event.set()

        if run.thread.is_alive() and run.thread is not current_thread():
            run.thread.join(timeout=2.0)

        if publish_event:
            self.__publish_event(
                session_id,
                "scenario",
                f"Scenario '{run.name}' stopped",
                scenario_running=False,
                scenario_name=run.name,
            )
            LOGGER.info("Lab %s scenario '%s' stopped", session_id, run.name)


    def __handle_sensor(self, session_id: str, room_id: str, sensor: str, payload: Any) -> None:
        if room_id != LabSession.ROOM_ID:
            LOGGER.warning("Ignoring Lab sensor event for unsupported room %s", room_id)
            return

        if not isinstance(payload, dict) or "value" not in payload:
            LOGGER.warning("Ignoring invalid Lab sensor payload for session %s", session_id)
            return

        try:
            self.__apply_sensor(session_id, sensor, payload["value"], source="manual")
        except (ValueError, KeyError) as exc:
            LOGGER.warning("Lab sensor update failed: %s", exc)
            self.__publish_event(session_id, "error", str(exc))


    def __apply_sensor(self, session_id: str, sensor: str, value: Any, *, source: str) -> None:
        session = self.__require_session(session_id)
        evaluation = session.apply_sensor(sensor, value)

        description = self.__describe_sensor(sensor, value)
        self.__publish_event(
            session_id,
            "sensor",
            description,
            source=source,
        )
        LOGGER.info("Lab %s %s sensor event: %s", session_id, source, description)
        self.__publish_evaluation(session, evaluation)
        self.__publish_state(session)


    def __evaluate_sessions(self) -> None:
        with self.__lock:
            sessions = tuple(self.__sessions.values())

        for session in sessions:
            evaluation = session.tick()

            state_changed = evaluation.after != evaluation.before
            if state_changed or evaluation.notification_action is not None:
                self.__publish_evaluation(session, evaluation)
                if state_changed:
                    self.__publish_state(session)


    def __publish_evaluation(self, session: LabSession, evaluation: LabEvaluation) -> None:
        session_id = session.session_id

        if evaluation.before.room_in_use != evaluation.after.room_in_use:
            value = self.__format_optional_bool(evaluation.after.room_in_use, "IN USE", "UNUSED")
            self.__publish_event(session_id, "derived", f"Room in use → {value}")

        for action in evaluation.alert_actions:
            self.__mqtt_client.publish(
                lab_topics.lab_command_topic(session_id, session.room_id, "alert"),
                {
                    "active": action.active,
                    "reason": action.reason,
                    "lab": True,
                    "session_id": session_id,
                },
                qos=1,
                retain=False,
            )
            self.__publish_event(
                session_id,
                "alert",
                "Alert → ACTIVE" if action.active else "Alert → CLEARED",
                reason=action.reason,
            )

        if evaluation.notification_action is not None and session.config.enable_test_notifications:
            action = evaluation.notification_action
            event_id = uuid.uuid4().hex
            self.__mqtt_client.publish(
                lab_notification_topic(session_id, session.room_id),
                {
                    "event_id": event_id,
                    "room_id": session.room_id,
                    "session_id": session_id,
                    "notification_type": action.notification_type,
                    "reason": action.reason,
                    "lab": True,
                    "test": True,
                },
                qos=1,
                retain=False,
            )
            self.__publish_event(
                session_id,
                "notification",
                "Test email requested — open Mailpit to confirm delivery",
                event_id=event_id,
            )
            LOGGER.info("Lab %s test notification requested (event_id=%s)", session_id, event_id)

        if evaluation.power_action is not None:
            action = evaluation.power_action
            self.__publish_event(session_id, "power", f"Power → {action.mode.upper()}", reason=action.reason)

        if evaluation.light_action is not None:
            action = evaluation.light_action
            self.__mqtt_client.publish(
                lab_topics.lab_command_topic(session_id, session.room_id, "light"),
                {"on": action.on, "reason": action.reason, "lab": True, "session_id": session_id},
                qos=1, retain=False,
            )
            self.__publish_event(session_id, "light", "Lights → ON" if action.on else "Lights → OFF", reason=action.reason)

        if evaluation.hvac_action is not None:
            action = evaluation.hvac_action
            self.__mqtt_client.publish(
                lab_topics.lab_command_topic(session_id, session.room_id, "hvac"),
                {
                    "mode": action.mode,
                    "reason": action.reason,
                    "lab": True,
                    "session_id": session_id,
                },
                qos=1,
                retain=False,
            )
            self.__publish_event(
                session_id,
                "hvac",
                f"HVAC → {action.mode.upper()}",
                reason=action.reason,
            )


    def __publish_state(self, session: LabSession) -> None:
        self.__mqtt_client.publish(
            lab_topics.lab_state_topic(session.session_id, session.room_id),
            asdict(session.snapshot()),
            qos=1,
            retain=False,
        )


    def __publish_event(self, session_id: str, event_type: str, message: str, **extra: Any) -> None:
        payload = {
            "timestamp": time.time(),
            "type": event_type,
            "message": message,
            **extra,
        }

        self.__mqtt_client.publish(
            lab_topics.lab_event_topic(session_id),
            payload,
            qos=1,
            retain=False,
        )


    def __clear_command_topics(self, session: LabSession) -> None:
        return


    def __require_session(self, session_id: str) -> LabSession:
        with self.__lock:
            session = self.__sessions.get(session_id)

        if session is None:
            raise KeyError("Lab session does not exist")

        return session


    @staticmethod
    def __number(payload: dict[str, Any], key: str, default: float, *, minimum: float) -> float:
        value = payload.get(key, default)

        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{key} must be numeric")

        value = float(value)
        if value < minimum:
            raise ValueError(f"{key} must be at least {minimum}")

        return value


    @staticmethod
    def __describe_sensor(sensor: str, value: Any) -> str:
        labels = {
            "window": "Window",
            "occupancy": "Occupancy",
            "motion": "Motion",
            "temperature": "Temperature",
            "co2": "CO₂",
            "power": "Power",
        }

        label = labels.get(sensor, sensor)

        if sensor == "window" and isinstance(value, bool):
            rendered = "OPEN" if value else "CLOSED"
        elif sensor == "occupancy" and isinstance(value, bool):
            rendered = "OCCUPIED" if value else "EMPTY"
        elif sensor == "motion" and isinstance(value, bool):
            rendered = "DETECTED" if value else "CLEAR"
        elif sensor == "temperature":
            rendered = f"{float(value):.1f} °C"
        elif sensor == "co2":
            rendered = f"{float(value):.0f} ppm"
        elif sensor == "power":
            rendered = f"{float(value):.0f} W"
        else:
            rendered = str(value)

        return f"{label} → {rendered}"


    @staticmethod
    def __format_optional_bool(value: bool | None, true_label: str, false_label: str) -> str:
        if value is None:
            return "UNKNOWN"
        return true_label if value else false_label
