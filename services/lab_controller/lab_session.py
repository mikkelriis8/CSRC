from __future__ import annotations

from dataclasses import dataclass
from threading import Lock

from CSRC import topics
from CSRC.lab.lab_config import LabConfig
from CSRC.room.room_controller import AlertAction, HVACAction, LightAction, NotificationAction, PowerAction, RoomController
from CSRC.room.room_state import RoomState


@dataclass(frozen=True, slots=True)
class LabEvaluation:
    before: RoomState
    after: RoomState
    alert_actions: tuple[AlertAction, ...]
    hvac_action: HVACAction | None
    notification_action: NotificationAction | None = None
    power_action: PowerAction | None = None
    light_action: LightAction | None = None


class LabSession:
    ROOM_ID = "LAB-1"

    def __init__(self, session_id: str, config: LabConfig) -> None:
        if not session_id:
            raise ValueError("session_id must not be empty")

        self.__session_id = session_id
        self.__config = config
        self.__room = self.__create_room(config)
        self.__lock = Lock()


    @property
    def session_id(self) -> str:
        return self.__session_id


    @property
    def room_id(self) -> str:
        return self.ROOM_ID


    @property
    def config(self) -> LabConfig:
        with self.__lock:
            return self.__config


    def snapshot(self) -> RoomState:
        with self.__lock:
            return self.__room.snapshot()


    def reset(self, config: LabConfig | None = None) -> RoomState:
        with self.__lock:
            if config is not None:
                self.__config = config

            self.__room = self.__create_room(self.__config)
            return self.__room.snapshot()


    def apply_sensor(self, sensor: str, value: bool | int | float, *, now: float | None = None) -> LabEvaluation:
        with self.__lock:
            before = self.__room.snapshot()
            alert_actions: list[AlertAction] = []

            if sensor == topics.WINDOW_SENSOR:
                self.__require_bool(sensor, value)
                alert_actions = self.__room.update_window(value, now=now)

            elif sensor == topics.OCCUPANCY_SENSOR:
                self.__require_bool(sensor, value)
                alert_actions = self.__room.update_occupancy(value, now=now)

            elif sensor == topics.MOTION_SENSOR:
                self.__require_bool(sensor, value)
                alert_actions = self.__room.update_motion(value, now=now)

            elif sensor == topics.TEMPERATURE_SENSOR:
                numeric = self.__require_number(sensor, value)
                self.__room.update_temperature(numeric)

            elif sensor == topics.CO2_SENSOR:
                numeric = self.__require_number(sensor, value)
                self.__room.update_co2(numeric)

            elif sensor == topics.POWER_SENSOR:
                numeric = self.__require_number(sensor, value)
                self.__room.update_power(numeric)

            else:
                raise ValueError(f"Unsupported sensor: {sensor}")

            hvac_action = self.__room.evaluate_hvac()
            power_action = self.__room.evaluate_power()
            light_action = self.__room.evaluate_light()
            notification_action = self.__room.evaluate_notification(now=now) if self.__config.enable_test_notifications else None
            after = self.__room.snapshot()

            return LabEvaluation(before=before, after=after, alert_actions=tuple(alert_actions), hvac_action=hvac_action, notification_action=notification_action, power_action=power_action, light_action=light_action)


    def tick(self, *, now: float | None = None) -> LabEvaluation:
        with self.__lock:
            before = self.__room.snapshot()
            alert_actions = self.__room.tick(now=now)
            hvac_action = self.__room.evaluate_hvac()
            power_action = self.__room.evaluate_power()
            light_action = self.__room.evaluate_light()
            notification_action = self.__room.evaluate_notification(now=now) if self.__config.enable_test_notifications else None
            after = self.__room.snapshot()

            return LabEvaluation(before=before, after=after, alert_actions=tuple(alert_actions), hvac_action=hvac_action, notification_action=notification_action, power_action=power_action, light_action=light_action)


    def __create_room(self, config: LabConfig) -> RoomController:
        return RoomController(
            room_id=self.ROOM_ID,
            alert_delay_seconds=config.alert_delay_seconds,
            motion_hold_seconds=config.motion_hold_seconds,
            hvac_min_temperature_c=config.hvac_min_temperature_c,
            hvac_max_temperature_c=config.hvac_max_temperature_c,
            hvac_co2_threshold_ppm=config.hvac_co2_threshold_ppm,
            notification_delay_seconds=config.notification_delay_seconds,
            power_threshold_w=config.power_threshold_w,
            light_delay_seconds=config.light_delay_seconds,
        )


    @staticmethod
    def __require_bool(sensor: str, value: object) -> None:
        if not isinstance(value, bool):
            raise ValueError(f"{sensor} requires a boolean value")


    @staticmethod
    def __require_number(sensor: str, value: object) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{sensor} requires a numeric value")

        return float(value)
