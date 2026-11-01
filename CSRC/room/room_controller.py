from __future__ import annotations

import time
from dataclasses import dataclass, replace
from threading import Lock

from CSRC.occupancy.occupancy_estimator import OccupancyEstimator
from CSRC.room.room_state import RoomState


@dataclass(frozen=True, slots=True)
class AlertAction:
    active: bool
    reason: str
    
    
class RoomController:
    def __init__(self, room_id: str, alert_delay_seconds: float = 300.0, motion_hold_seconds: float = 300.0) -> None:
        if not room_id:
            raise ValueError("room_id must not be empty")
        if alert_delay_seconds <= 0:
            raise ValueError("alert_delay_seconds must be greater than zero")
        if motion_hold_seconds <= 0:
            raise ValueError("motion_hold_seconds must be greater than zero")

        self.__state = RoomState(room_id=room_id)
        self.__alert_delay_seconds = alert_delay_seconds
        self.__motion_hold_seconds = motion_hold_seconds
        self.__violation_started_at: float | None = None
        self.__lock = Lock()
        self.__occupancy_estimator = OccupancyEstimator(motion_hold_seconds=self.__motion_hold_seconds)
        
    @property
    def room_id(self) -> str:
        return self.__state.room_id
    
    def update_window(self, window_open: bool, *, now: float | None = None) -> list[AlertAction]:
        with self.__lock:
            t = self.__current_time(now)
            self.__state.window_open = window_open
            self.__refresh_room_in_use(t)
            return self.__evaluate(t)

    def update_occupancy(self, occupied: bool, *, now: float | None = None) -> list[AlertAction]:
        with self.__lock:
            t = self.__current_time(now)
            self.__state.occupied = occupied
            self.__occupancy_estimator.update_occupancy(occupied)
            self.__refresh_room_in_use(t)
            return self.__evaluate(t)

    def update_motion(self, motion_detected: bool, *, now: float | None = None) -> list[AlertAction]:
        with self.__lock:
            t = self.__current_time(now)
            self.__state.motion_detected = motion_detected
            self.__occupancy_estimator.update_motion(motion_detected, now=t)
            self.__refresh_room_in_use(t)
            return self.__evaluate(t)

    def tick(self, *, now: float | None = None) -> list[AlertAction]:
        with self.__lock:
            t = self.__current_time(now)
            self.__refresh_room_in_use(t)
            return self.__evaluate(t)
        
    def snapshot(self) -> RoomState:
        with self.__lock:
            return replace(self.__state)
        
    @staticmethod
    def __current_time(now: float | None) -> float:
        return time.monotonic() if now is None else now
    
    def __refresh_room_in_use(self, now: float) -> None:
        self.__state.room_in_use = self.__occupancy_estimator.estimate(now=now)
    
    def __evaluate(self, now: float) -> list[AlertAction]:
        violation_active = self.__state.window_open is True and self.__state.room_in_use is False
        
        if not violation_active:
            self.__violation_started_at = None
            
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
