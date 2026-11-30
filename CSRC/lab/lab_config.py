from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any


DEFAULT_ALERT_DELAY_SECONDS = 5.0
DEFAULT_MOTION_HOLD_SECONDS = 5.0
DEFAULT_NOTIFICATION_DELAY_SECONDS = 5.0
DEFAULT_HVAC_MIN_TEMPERATURE_C = 20.0
DEFAULT_HVAC_MAX_TEMPERATURE_C = 24.0
DEFAULT_HVAC_CO2_THRESHOLD_PPM = 1000.0
DEFAULT_POWER_THRESHOLD_W = 1000.0
DEFAULT_LIGHT_DELAY_SECONDS = 5.0


@dataclass(frozen=True, slots=True)
class LabConfig:
    alert_delay_seconds: float = DEFAULT_ALERT_DELAY_SECONDS
    motion_hold_seconds: float = DEFAULT_MOTION_HOLD_SECONDS
    notification_delay_seconds: float = DEFAULT_NOTIFICATION_DELAY_SECONDS
    enable_test_notifications: bool = False
    hvac_min_temperature_c: float = DEFAULT_HVAC_MIN_TEMPERATURE_C
    hvac_max_temperature_c: float = DEFAULT_HVAC_MAX_TEMPERATURE_C
    hvac_co2_threshold_ppm: float = DEFAULT_HVAC_CO2_THRESHOLD_PPM
    power_threshold_w: float = DEFAULT_POWER_THRESHOLD_W
    light_delay_seconds: float = DEFAULT_LIGHT_DELAY_SECONDS

    def __post_init__(self) -> None:
        if self.alert_delay_seconds <= 0:
            raise ValueError("alert_delay_seconds must be greater than zero")
        if self.motion_hold_seconds <= 0:
            raise ValueError("motion_hold_seconds must be greater than zero")
        if self.notification_delay_seconds <= 0:
            raise ValueError("notification_delay_seconds must be greater than zero")
        if not isinstance(self.enable_test_notifications, bool):
            raise ValueError("enable_test_notifications must be boolean")
        if self.hvac_min_temperature_c >= self.hvac_max_temperature_c:
            raise ValueError("hvac_min_temperature_c must be lower than hvac_max_temperature_c")
        if self.hvac_co2_threshold_ppm <= 0:
            raise ValueError("hvac_co2_threshold_ppm must be greater than zero")
        if not math.isfinite(self.power_threshold_w) or self.power_threshold_w <= 0:
            raise ValueError("power_threshold_w must be a positive finite number")
        if not math.isfinite(self.light_delay_seconds) or self.light_delay_seconds <= 0:
            raise ValueError("light_delay_seconds must be a positive finite number")

    @classmethod
    def from_payload(cls, payload: dict[str, Any] | None) -> "LabConfig":
        if payload is None:
            payload = {}
        elif not isinstance(payload, dict):
            raise ValueError("Lab config must be a JSON object")

        return cls(
            alert_delay_seconds=cls.__number(payload, "alert_delay_seconds", DEFAULT_ALERT_DELAY_SECONDS,),
            motion_hold_seconds=cls.__number(payload, "motion_hold_seconds", DEFAULT_MOTION_HOLD_SECONDS,),
            notification_delay_seconds=cls.__number(payload, "notification_delay_seconds", DEFAULT_NOTIFICATION_DELAY_SECONDS,),
            enable_test_notifications=cls.__boolean(payload, "enable_test_notifications", False),
            hvac_min_temperature_c=cls.__number(payload, "hvac_min_temperature_c", DEFAULT_HVAC_MIN_TEMPERATURE_C,),
            hvac_max_temperature_c=cls.__number(payload, "hvac_max_temperature_c", DEFAULT_HVAC_MAX_TEMPERATURE_C,),
            hvac_co2_threshold_ppm=cls.__number(payload, "hvac_co2_threshold_ppm", DEFAULT_HVAC_CO2_THRESHOLD_PPM,),
            power_threshold_w=cls.__number(payload, "power_threshold_w", DEFAULT_POWER_THRESHOLD_W),
            light_delay_seconds=cls.__number(payload, "light_delay_seconds", DEFAULT_LIGHT_DELAY_SECONDS),
        )


    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


    @staticmethod
    def __number(payload: dict[str, Any], key: str, default: float) -> float:
        value = payload.get(key, default)

        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"{key} must be numeric")

        return float(value)

    @staticmethod
    def __boolean(payload: dict[str, Any], key: str, default: bool) -> bool:
        value = payload.get(key, default)
        if not isinstance(value, bool):
            raise ValueError(f"{key} must be boolean")
        return value
