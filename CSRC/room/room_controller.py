from __future__ import annotations

import time
from dataclasses import dataclass, replace
from threading import Lock

from CSRC.room.room_state import RoomState


@dataclass(frozen=True, slots=True)
class AlertAction:
    active: bool
    reason: str
    
    
class RoomController:
    def __init__(self, room_id: str, alert_delay_seconds: float = 300.0) -> None:
        if not room_id:
            raise ValueError("room_id must not be empty")
        if alert_delay_seconds <= 0:
            raise ValueError("alert_delay_seconds must be greater than zero")
        
        self.__state = RoomState(room_id=room_id)
        self.__alert_delay_seconds = alert_delay_seconds
        self.__violation_started_at: float | None = None
        self.__lock = Lock()
        
    @property
    def room_id(self) -> str:
        return self.__state.room_id
    
    def update_window(self, window_open: bool, *, now: float | None = None) -> list[AlertAction]:
        with self.__lock:
            self.__state.window_open = window_open
            return self.__evaluate(self.__current_time(now))

    def update_occupancy(self, occupied: bool, *, now: float | None = None) -> list[AlertAction]:
        with self.__lock:
            self.__state.occupied = occupied
            return self.__evaluate(self.__current_time(now))

    def tick(self, *, now: float | None = None) -> list[AlertAction]:
        with self.__lock:
            return self.__evaluate(self.__current_time(now))
        
    def snapshot(self) -> RoomState:
        with self.__lock:
            return replace(self.__state)
        
    @staticmethod
    def __current_time(now: float | None) -> float:
        return time.monotonic() if now is None else now
    
    def __evaluate(self, now: float) -> list[AlertAction]:
        violation_active = self.__state.window_open is True and self.__state.occupied is False
        
        if not violation_active:
            self.__violation_started_at = None
            
            if self.__state.alert_active:
                self.__state.alert_active = False
                return [AlertAction(active=False, reason="condition_cleared")]
            
            return []
        
        if self.__violation_started_at is None:
            self.__violation_started_at = now
            return []
        
        elapsed = now - self.__violation_started_at
        
        if not self.__state.alert_active and elapsed >= self.__alert_delay_seconds:
            self.__state.alert_active = True
            return [AlertAction(active=True, reason="window_open_while_unoccupied")]
        
        return []
