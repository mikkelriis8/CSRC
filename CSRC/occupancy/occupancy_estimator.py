from __future__ import annotations


class OccupancyEstimator:
    def __init__(self, motion_hold_seconds: float = 300.0) -> None:
        if motion_hold_seconds <= 0:
            raise ValueError("motion_hold_seconds must be greater than zero")
        
        self.__motion_hold_seconds = motion_hold_seconds
        self.__occupied: bool | None = None
        self.__last_motion_at: float | None = None
        
    def update_occupancy(self, occupied: bool) -> None:
        self.__occupied = occupied
        
    def update_motion(self, motion_detected: bool, *, now: float) -> None:
        if motion_detected:
            self.__last_motion_at = now
            
    def estimate(self, *, now: float) -> bool | None:
        if self.__occupied is True:
            return True
        if self.__has_recent_motion(now):
            return True
        if self.__occupied is False:
            return False
        if self.__last_motion_at is not None:
            return False
        return None
    
    def __has_recent_motion(self, now: float) -> bool:
        if self.__last_motion_at is None:
            return False
        return (now - self.__last_motion_at) < self.__motion_hold_seconds
