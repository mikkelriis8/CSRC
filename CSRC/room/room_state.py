from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class RoomState:
    room_id: str
    window_open: bool | None = None
    occupied: bool | None = None
    alert_active: bool = False
