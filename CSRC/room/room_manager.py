from __future__ import annotations

import logging
from threading import Lock

from CSRC.room.room_controller import RoomController

LOGGER = logging.getLogger(__name__)


class RoomManager:
    def __init__(
        self,
        alert_delay_seconds: float = 300.0,
        motion_hold_seconds: float = 300.0,
        hvac_min_temperature_c: float = 20.0,
        hvac_max_temperature_c: float = 24.0,
        hvac_co2_threshold_ppm: float = 1000.0,
        notification_delay_seconds: float = 600.0,
        power_threshold_w: float = 1000.0,
        light_delay_seconds: float = 300.0,
    ) -> None:
        if alert_delay_seconds <= 0:
            raise ValueError("alert_delay_seconds must be greater than zero")
        if motion_hold_seconds <= 0:
            raise ValueError("motion_hold_seconds must be greater than zero")
        if notification_delay_seconds <= 0:
            raise ValueError("notification_delay_seconds must be greater than zero")

        self.__alert_delay_seconds = alert_delay_seconds
        self.__notification_delay_seconds = notification_delay_seconds
        self.__motion_hold_seconds = motion_hold_seconds
        self.__hvac_min_temperature_c = hvac_min_temperature_c
        self.__hvac_max_temperature_c = hvac_max_temperature_c
        self.__hvac_co2_threshold_ppm = hvac_co2_threshold_ppm
        self.__power_threshold_w = power_threshold_w
        self.__light_delay_seconds = light_delay_seconds

        self.__rooms: dict[str, RoomController] = {}
        self.__lock = Lock()

    def get_or_create(self, room_id: str) -> RoomController:
        if not room_id:
            raise ValueError("room_id must not be empty")

        with self.__lock:
            room = self.__rooms.get(room_id)

            if room is None:
                room = RoomController(
                    room_id=room_id,
                    alert_delay_seconds=self.__alert_delay_seconds,
                    motion_hold_seconds=self.__motion_hold_seconds,
                    hvac_min_temperature_c=self.__hvac_min_temperature_c,
                    hvac_max_temperature_c=self.__hvac_max_temperature_c,
                    hvac_co2_threshold_ppm=self.__hvac_co2_threshold_ppm,
                    notification_delay_seconds=self.__notification_delay_seconds,
                    power_threshold_w=self.__power_threshold_w,
                    light_delay_seconds=self.__light_delay_seconds,
                )
                self.__rooms[room_id] = room
                LOGGER.info("Created room controller for room %s (alert delay %.1fs, motion hold %.1fs)", room_id, self.__alert_delay_seconds, self.__motion_hold_seconds)

            return room

    def get_all(self) -> tuple[RoomController, ...]:
        with self.__lock:
            return tuple(self.__rooms.values())
