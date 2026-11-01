from __future__ import annotations

import logging
from threading import Lock

from CSRC.room.room_controller import RoomController

LOGGER = logging.getLogger(__name__)


class RoomManager:
    def __init__(self, alert_delay_seconds: float = 300.0, motion_hold_seconds: float = 300.0) -> None:
        if alert_delay_seconds <= 0:
            raise ValueError("alert_delay_seconds must be greater than zero")
        if motion_hold_seconds <= 0:
            raise ValueError("motion_hold_seconds must be greater than zero")

        self.__alert_delay_seconds = alert_delay_seconds
        self.__motion_hold_seconds = motion_hold_seconds
        self.__rooms: dict[str, RoomController] = {}
        self.__lock = Lock()
        
    def get_or_create(self, room_id: str) -> RoomController:
        if not room_id:
            raise ValueError("room_id must not be empty")
        
        with self.__lock:
            room = self.__rooms.get(room_id)
            
            if room is None:
                room = RoomController(room_id=room_id, alert_delay_seconds=self.__alert_delay_seconds, motion_hold_seconds=self.__motion_hold_seconds)
                self.__rooms[room_id] = room
                
                LOGGER.info("Created room controller for room %s (alert delay %.1fs, motion hold %.1fs)", room_id, self.__alert_delay_seconds, self.__motion_hold_seconds)
                
            return room
        
    def get_all(self) -> tuple[RoomController, ...]:
        with self.__lock:
            return tuple(self.__rooms.values())
