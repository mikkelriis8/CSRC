from __future__ import annotations

from dataclasses import asdict, dataclass, field
from threading import Lock
from typing import Any

from CSRC.lab.lab_config import LabConfig
from services.dashboard.digital_twin import RoomTwin


@dataclass(frozen=True, slots=True)
class LabEvent:
    timestamp: float
    type: str
    message: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class LabSessionRecord:
    session_id: str
    room_id: str
    config: LabConfig
    twin: RoomTwin | None = None
    scenario_name: str | None = None
    scenario_running: bool = False
    events: list[LabEvent] = field(default_factory=list)


class LabStore:
    MAX_EVENTS = 200

    def __init__(self) -> None:
        self.__sessions: dict[str, LabSessionRecord] = {}
        self.__lock = Lock()


    def create(self, session_id: str, room_id: str, config: LabConfig) -> None:
        with self.__lock:
            if session_id in self.__sessions:
                raise ValueError("Lab session already exists")

            self.__sessions[session_id] = LabSessionRecord(session_id=session_id, room_id=room_id, config=config)


    def exists(self, session_id: str) -> bool:
        with self.__lock:
            return session_id in self.__sessions


    def remove(self, session_id: str) -> None:
        with self.__lock:
            self.__sessions.pop(session_id, None)


    def update_twin(self, session_id: str, twin: RoomTwin) -> None:
        with self.__lock:
            record = self.__sessions.get(session_id)
            if record is None:
                return

            record.twin = twin


    def add_event(self, session_id: str, event: LabEvent) -> None:
        with self.__lock:
            record = self.__sessions.get(session_id)
            if record is None:
                return

            config = event.metadata.get("config")
            if isinstance(config, dict):
                try:
                    record.config = LabConfig.from_payload(config)
                except ValueError:
                    pass

            if "scenario_running" in event.metadata:
                record.scenario_running = bool(event.metadata["scenario_running"])

            if "scenario_name" in event.metadata:
                scenario_name = event.metadata["scenario_name"]
                record.scenario_name = scenario_name if isinstance(scenario_name, str) else None

            record.events.append(event)
            if len(record.events) > self.MAX_EVENTS:
                del record.events[:-self.MAX_EVENTS]


    def snapshot(self, session_id: str) -> dict[str, Any] | None:
        with self.__lock:
            record = self.__sessions.get(session_id)
            if record is None:
                return None

            return {
                "session_id": record.session_id,
                "room_id": record.room_id,
                "config": record.config.as_dict(),
                "room": asdict(record.twin) if record.twin is not None else None,
                "scenario": {
                    "name": record.scenario_name,
                    "running": record.scenario_running,
                },
                "events": [
                    {
                        "timestamp": event.timestamp,
                        "type": event.type,
                        "message": event.message,
                        **event.metadata,
                    }
                    for event in record.events
                ],
            }
