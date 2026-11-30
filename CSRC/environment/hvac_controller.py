from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class HVACMode(StrEnum):
    OFF = "off"
    AUTO = "auto"
    VENTILATE = "ventilate"
    HEAT = "heat"
    COOL = "cool"


@dataclass(frozen=True, slots=True)
class HVACDecision:
    mode: HVACMode
    reason: str


class HVACController:
    def __init__(self, min_temperature_c: float = 20.0, max_temperature_c: float = 24.0, co2_threshold_ppm: float = 1000.0) -> None:
        if min_temperature_c >= max_temperature_c:
            raise ValueError("min_temperature_c must be lower than max_temperature_c")
        if co2_threshold_ppm <= 0:
            raise ValueError("co2_threshold_ppm must be greater than zero")

        self.__min_temperature_c = min_temperature_c
        self.__max_temperature_c = max_temperature_c
        self.__co2_threshold_ppm = co2_threshold_ppm


    def decide(self, *, window_open: bool | None, room_in_use: bool | None, temperature_c: float | None, co2_ppm: float | None) -> HVACDecision | None:
        if window_open is None or room_in_use is None:
            return None

        if window_open:
            return HVACDecision(mode=HVACMode.OFF, reason="window_open")

        if not room_in_use:
            return HVACDecision(mode=HVACMode.OFF, reason="room_unused")

        if co2_ppm is not None and co2_ppm >= self.__co2_threshold_ppm:
            return HVACDecision(mode=HVACMode.VENTILATE, reason="high_co2")

        if temperature_c is not None and temperature_c < self.__min_temperature_c:
            return HVACDecision(mode=HVACMode.HEAT, reason="temperature_low")

        if temperature_c is not None and temperature_c > self.__max_temperature_c:
            return HVACDecision(mode=HVACMode.COOL, reason="temperature_high")

        return HVACDecision(mode=HVACMode.AUTO, reason="normal_conditions")
