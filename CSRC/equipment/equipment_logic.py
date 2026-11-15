from __future__ import annotations

import math
import time

from CSRC.room.room_state import RoomState


class EquipmentLogic:
    def __init__(self, state: RoomState, light_delay_seconds: float = 300.0) -> None:
        if isinstance(light_delay_seconds, bool) or not isinstance(light_delay_seconds, (int, float)) or not math.isfinite(light_delay_seconds) or light_delay_seconds <= 0:
            raise ValueError("light_delay_seconds must be a positive finite number")
        self.__state = state
        self.__delay = light_delay_seconds
        self.__deadline: float | None = None


    def update_motion(self, detected: bool, *, now: float | None = None) -> None:
        if detected:
            t = time.monotonic() if now is None else now
            self.__state.light_on = True
            self.__deadline = t + self.__delay


    def tick(self, *, now: float | None = None) -> None:
        t = time.monotonic() if now is None else now
        if self.__deadline is not None and t >= self.__deadline:
            self.__state.light_on = False
            self.__deadline = None
