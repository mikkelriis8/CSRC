from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class RoomState:
    room_id: str

    window_open: bool | None = None
    occupied: bool | None = None
    motion_detected: bool | None = None
    temperature_c: float | None = None
    co2_ppm: float | None = None
    power_w: float | None = None
    light_on: bool | None = None

    room_in_use: bool | None = None

    alert_active: bool = False
    hvac_mode: str | None = None
    hvac_reason: str | None = None
    power_mode: str | None = None
    power_reason: str | None = None
