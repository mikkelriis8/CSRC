from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class RoomTwin:
    room_id: str

    window_open: bool | None
    occupied: bool | None
    motion_detected: bool | None
    temperature_c: float | None
    co2_ppm: float | None

    room_in_use: bool | None

    alert_active: bool
    hvac_mode: str | None
    hvac_reason: str | None
    power_w: float | None = None
    power_mode: str | None = None
    power_reason: str | None = None
    light_on: bool | None = None

    @classmethod
    def from_payload(cls, room_id: str, payload: dict[str, Any]) -> "RoomTwin":
        if not room_id:
            raise ValueError("room_id must not be empty")

        payload_room_id = payload.get("room_id")
        if payload_room_id is not None and payload_room_id != room_id:
            raise ValueError(f"room_id in payload ({payload_room_id}) does not match expected room_id ({room_id})")

        return cls(
            room_id=room_id,
            window_open=cls.__optional_bool(payload, "window_open"),
            occupied=cls.__optional_bool(payload, "occupied"),
            motion_detected=cls.__optional_bool(payload, "motion_detected"),
            temperature_c=cls.__optional_number(payload, "temperature_c"),
            co2_ppm=cls.__optional_number(payload, "co2_ppm"),
            room_in_use=cls.__optional_bool(payload, "room_in_use"),
            alert_active=cls.__required_bool(payload, "alert_active"),
            hvac_mode=cls.__optional_string(payload, "hvac_mode"),
            hvac_reason=cls.__optional_string(payload, "hvac_reason"),
            power_w=cls.__optional_number(payload, "power_w"),
            power_mode=cls.__optional_string(payload, "power_mode"),
            power_reason=cls.__optional_string(payload, "power_reason"),
            light_on=cls.__optional_bool(payload, "light_on"),
        )


    @staticmethod
    def __required_bool(payload: dict[str, Any], key: str) -> bool:
        value = payload.get(key)
        if not isinstance(value, bool):
            raise ValueError(f"{key} must be a boolean")
        return value


    @staticmethod
    def __optional_bool(payload: dict[str, Any], key: str) -> bool | None:
        value = payload.get(key)
        if value is None:
            return None
        if not isinstance(value, bool):
            raise ValueError(f"{key} must be a boolean or null")
        return value


    @staticmethod
    def __optional_number(payload: dict[str, Any], key: str) -> float | None:
        value = payload.get(key)
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{key} must be a number or null")
        return float(value)


    @staticmethod
    def __optional_string(payload: dict[str, Any], key: str) -> str | None:
        value = payload.get(key)
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError(f"{key} must be a string or null")
        return value
