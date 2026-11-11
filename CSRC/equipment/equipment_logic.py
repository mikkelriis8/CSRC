from __future__ import annotations

import time
from CSRC.room.room_state import RoomState

class EquipmentLogic:
    def __init__(
    self,
    state : RoomState,
    light_delay_seconds: float = 300.0,
    ) -> None:

        self.__state = state
        self.__light_delay_seconds = light_delay_seconds
        self.__deadline = None


    def update_light(self, motion_detected: bool | None, *, now: float | None = None) -> None:
        if motion_detected is True:
            t = time.monotonic() if now is None else now

            self.__state.light = True

            self.__deadline = t + self.__light_delay_seconds


    def tick(self, *, now: float | None = None) -> None:
        t = time.monotonic() if now is None else now
        
        if self.__deadline is None:
            return

        if t >= self.__deadline:
            self.__state.light = False
            self.__deadline = None
            
 

        

