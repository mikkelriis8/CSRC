from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum


class PowerMode(StrEnum):
    OFF = "off"
    NORMAL = "normal"
    HIGH = "high"


@dataclass(frozen=True, slots=True)
class PowerDecision:
    mode: PowerMode
    reason: str


class PowerController:
    def __init__(self, power_threshold_w: float = 1000.0) -> None:
        if not isinstance(power_threshold_w, (int, float)) or isinstance(power_threshold_w, bool) or not math.isfinite(power_threshold_w) or power_threshold_w <= 0:
            raise ValueError("power_threshold_w must be a positive finite number")

        self.__threshold_w = power_threshold_w


    def decide(self, *, power_w: float | None) -> PowerDecision | None:
        if power_w is None:
            return None
        if isinstance(power_w, bool) or not isinstance(power_w, (int, float)) or not math.isfinite(power_w) or power_w < 0:
            raise ValueError("power_w must be a non-negative finite number")
        if power_w == 0:
            return PowerDecision(PowerMode.OFF, "zero_power")

        if power_w > self.__threshold_w:
            return PowerDecision(PowerMode.HIGH, "above_threshold")

        return PowerDecision(PowerMode.NORMAL, "within_threshold")
