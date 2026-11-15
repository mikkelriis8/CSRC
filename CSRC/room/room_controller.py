from __future__ import annotations

import math
import time
from dataclasses import dataclass, replace
from threading import Lock

from CSRC.environment.hvac_controller import HVACController, HVACDecision
from CSRC.equipment.equipment_logic import EquipmentLogic
from CSRC.power.power_controller import PowerController, PowerDecision
from CSRC.occupancy.occupancy_estimator import OccupancyEstimator
from CSRC.room.room_state import RoomState


@dataclass(frozen=True, slots=True)
class AlertAction:
    active: bool
    reason: str


@dataclass(frozen=True, slots=True)
class HVACAction:
    mode: str
    reason: str


@dataclass(frozen=True, slots=True)
class PowerAction:
    mode: str
    reason: str


@dataclass(frozen=True, slots=True)
class LightAction:
    on: bool
    reason: str


@dataclass(frozen=True, slots=True)
class NotificationAction:
    notification_type: str
    reason: str


class RoomController:
    def __init__(
        self,
        room_id: str,
        alert_delay_seconds: float = 300.0,
        motion_hold_seconds: float = 300.0,
        hvac_min_temperature_c: float = 20.0,
        hvac_max_temperature_c: float = 24.0,
        hvac_co2_threshold_ppm: float = 1000.0,
        notification_delay_seconds: float = 600.0,
        power_threshold_w: float = 1000.0,
        light_delay_seconds: float = 300.0,
    ) -> None:
        if not room_id:
            raise ValueError("room_id must not be empty")
        if alert_delay_seconds <= 0:
            raise ValueError("alert_delay_seconds must be greater than zero")
        if motion_hold_seconds <= 0:
            raise ValueError("motion_hold_seconds must be greater than zero")
        if notification_delay_seconds <= 0:
            raise ValueError("notification_delay_seconds must be greater than zero")

        self.__state = RoomState(room_id=room_id)
        self.__alert_delay_seconds = alert_delay_seconds
        self.__notification_delay_seconds = notification_delay_seconds
        self.__notification_emitted = False
        self.__violation_started_at: float | None = None
        self.__lock = Lock()
        self.__last_light_command: bool | None = None

        self.__occupancy_estimator = OccupancyEstimator(motion_hold_seconds=motion_hold_seconds)
        self.__hvac_controller = HVACController(min_temperature_c=hvac_min_temperature_c, max_temperature_c=hvac_max_temperature_c, co2_threshold_ppm=hvac_co2_threshold_ppm)
        self.__power_controller = PowerController(power_threshold_w=power_threshold_w)
        self.__equipment_logic = EquipmentLogic(self.__state, light_delay_seconds=light_delay_seconds)


    @property
    def room_id(self) -> str:
        return self.__state.room_id


    def update_window(self, window_open: bool, *, now: float | None = None) -> list[AlertAction]:
        with self.__lock:
            t = self.__current_time(now)
            self.__state.window_open = window_open
            self.__refresh_room_in_use(t)
            return self.__evaluate_alert(t)


    def update_occupancy(self, occupied: bool, *, now: float | None = None) -> list[AlertAction]:
        with self.__lock:
            t = self.__current_time(now)
            self.__state.occupied = occupied
            self.__occupancy_estimator.update_occupancy(occupied)
            self.__refresh_room_in_use(t)
            return self.__evaluate_alert(t)


    def update_motion(self, motion_detected: bool, *, now: float | None = None) -> list[AlertAction]:
        with self.__lock:
            t = self.__current_time(now)
            self.__state.motion_detected = motion_detected
            self.__occupancy_estimator.update_motion(motion_detected, now=t)
            self.__equipment_logic.update_motion(motion_detected, now=t)
            self.__refresh_room_in_use(t)
            return self.__evaluate_alert(t)


    def update_temperature(self, temperature_c: float) -> None:
        with self.__lock:
            self.__state.temperature_c = temperature_c


    def update_co2(self, co2_ppm: float) -> None:
        if co2_ppm < 0:
            raise ValueError("co2_ppm must be zero or greater")
        with self.__lock:
            self.__state.co2_ppm = co2_ppm


    def update_power(self, power_w: float) -> None:
        if isinstance(power_w, bool) or not isinstance(power_w, (int, float)) or not math.isfinite(power_w) or power_w < 0:
            raise ValueError("power_w must be a non-negative finite number")
        with self.__lock:
            self.__state.power_w = float(power_w)


    def tick(self, *, now: float | None = None) -> list[AlertAction]:
        with self.__lock:
            t = self.__current_time(now)
            self.__refresh_room_in_use(t)
            self.__equipment_logic.tick(now=t)
            return self.__evaluate_alert(t)


    def evaluate_hvac(self) -> HVACAction | None:
            with self.__lock:
                decision = self.__hvac_controller.decide(
                    window_open=self.__state.window_open,
                    room_in_use=self.__state.room_in_use,
                    temperature_c=self.__state.temperature_c,
                    co2_ppm=self.__state.co2_ppm,
                )

                if decision is None:
                    return None

                if self.__same_hvac_state(decision):
                    return None

                self.__state.hvac_mode = decision.mode.value
                self.__state.hvac_reason = decision.reason

                return HVACAction(mode=decision.mode.value, reason=decision.reason)


    def evaluate_power(self) -> PowerAction | None:
        with self.__lock:
            decision = self.__power_controller.decide(power_w=self.__state.power_w)
            if decision is None or (self.__state.power_mode == decision.mode.value and self.__state.power_reason == decision.reason):
                return None
            self.__state.power_mode = decision.mode.value
            self.__state.power_reason = decision.reason
            return PowerAction(mode=decision.mode.value, reason=decision.reason)


    def evaluate_light(self) -> LightAction | None:
        with self.__lock:
            state = self.__state.light_on
            if state is None or state == self.__last_light_command:
                return None
            self.__last_light_command = state
            return LightAction(on=state, reason="motion_detected" if state else "motion_timeout")


    def evaluate_notification(self, *, now: float | None = None) -> NotificationAction | None:
        with self.__lock:
            if not self.__state.alert_active or self.__notification_emitted:
                return None
            if self.__violation_started_at is None:
                return None

            elapsed = self.__current_time(now) - self.__violation_started_at
            if elapsed < self.__alert_delay_seconds + self.__notification_delay_seconds:
                return None

            self.__notification_emitted = True
            return NotificationAction(notification_type="window_left_open", reason="window_open_while_unoccupied")


    def snapshot(self) -> RoomState:
        with self.__lock:
            return replace(self.__state)


    @staticmethod
    def __current_time(now: float | None) -> float:
        return time.monotonic() if now is None else now


    def __refresh_room_in_use(self, now: float) -> None:
        self.__state.room_in_use = self.__occupancy_estimator.estimate(now=now)


    def __same_hvac_state(self, decision: HVACDecision) -> bool:
        return self.__state.hvac_mode == decision.mode.value and self.__state.hvac_reason == decision.reason


    def __evaluate_alert(self, now: float) -> list[AlertAction]:
        violation_active = self.__state.window_open is True and self.__state.room_in_use is False

        if not violation_active:
            self.__violation_started_at = None
            self.__notification_emitted = False
            if self.__state.alert_active:
                self.__state.alert_active = False
                return [AlertAction(active=False, reason="condition_cleared")]
            return []

        if self.__violation_started_at is None:
            self.__violation_started_at = now
            return []

        if not self.__state.alert_active and (now - self.__violation_started_at) >= self.__alert_delay_seconds:
            self.__state.alert_active = True
            return [AlertAction(active=True, reason="window_open_while_unoccupied")]

        return []
