from __future__ import annotations

from threading import Lock

from services.dashboard.digital_twin import RoomTwin


class DigitalTwinStore:
    def __init__(self) -> None:
        self.__rooms: dict[str, RoomTwin] = {}
        self.__lock = Lock()


    def update(self, twin: RoomTwin) -> None:
        with self.__lock:
            self.__rooms[twin.room_id] = twin


    def get(self, room_id: str) -> RoomTwin | None:
        with self.__lock:
            return self.__rooms.get(room_id)


    def get_all(self) -> tuple[RoomTwin, ...]:
        with self.__lock:
            return tuple(self.__rooms[room_id] for room_id in sorted(self.__rooms))
