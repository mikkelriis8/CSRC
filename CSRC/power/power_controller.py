from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class PowerMode(StrEnum):
    OFF = "no kWh usage"
    NORMAL = "normal"
    EXCEEDED = "kWh exceeded"


@dataclass(frozen=True, slots=True)
class PowerDecision:
    mode: PowerMode
    reason: str


class PowerController:
    def __init__(self, power_threshold_kwh: float = 30.0) -> None:
        if power_threshold_kwh <= 0:
            raise ValueError("power_threshold_kwh must be greater than zero")
        
        self.__power_threshold_kwh = power_threshold_kwh


    def decide(self, *, power_kwh: float | None) -> PowerDecision | None:
        if power_kwh is not None and power_kwh == 0:
            return PowerDecision(mode=PowerMode.OFF, reason="kWh is zero")
        
        if power_kwh is not None and power_kwh > self.__power_threshold_kwh:
            return PowerDecision(mode=PowerMode.EXCEEDED, reason="kWh above threshold")

        return PowerDecision(mode=PowerMode.NORMAL, reason="kWh under threshold")
