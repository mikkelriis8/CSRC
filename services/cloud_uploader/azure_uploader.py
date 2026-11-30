from __future__ import annotations

import logging
import math
import os
import time
from threading import Event
from typing import Callable
from urllib.parse import urlsplit

import httpx

from services.cloud_uploader.sqlite_buffer import SQLiteBuffer

LOGGER = logging.getLogger(__name__)


class AzureUploader:
    def __init__(self, buffer: SQLiteBuffer, *, url: str, function_key: str,
                 send: Callable = httpx.post) -> None:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("AZURE_INGEST_URL must be an HTTPS endpoint")
        if not function_key or function_key == "REPLACE_WITH_YOUR_TEAM_INGEST_KEY":
            raise ValueError("AZURE_FUNCTION_KEY is missing")
        self.__buffer = buffer
        self.__url = url
        self.__key = function_key
        self.__send = send

    @classmethod
    def from_environment(cls, buffer: SQLiteBuffer) -> AzureUploader:
        return cls(buffer, url=os.getenv("AZURE_INGEST_URL", ""),
                   function_key=os.getenv("AZURE_FUNCTION_KEY", ""))

    def upload(self, message: dict) -> str:
        """Return delivered, retry, authentication, blocked, or skipped."""
        message_id = message["id"]
        if not self.__buffer.increment_attempts(message_id):
            return "skipped"
        try:
            response = self.__send(self.__url, headers={"x-functions-key": self.__key},
                                   json=message["envelope"], timeout=15.0)
        except httpx.RequestError:
            LOGGER.warning("Azure connection failed; event %s remains pending", message["event_id"])
            return "retry"

        code = response.status_code
        if code in (401, 403):
            LOGGER.error("Azure authentication failed (HTTP %s); events remain pending", code)
            return "authentication"
        if code in (408, 429) or 500 <= code <= 599:
            LOGGER.warning("Azure returned HTTP %s; event remains pending", code)
            return "retry"
        if code not in (200, 201):
            self.__buffer.mark_blocked(message_id)
            LOGGER.error("Event %s blocked: HTTP %s", message["event_id"], code)
            return "blocked"
        try:
            receipt = response.json()
        except ValueError:
            LOGGER.warning("Azure returned invalid JSON; event remains pending")
            return "retry"
        if not self.__confirmed(message, code, receipt):
            LOGGER.warning("Azure did not confirm event %s; event remains pending", message["event_id"])
            return "retry"
        if not self.__buffer.mark_delivered(message_id):
            return "skipped"
        LOGGER.info("Azure confirmed event %s", message["event_id"])
        return "delivered"

    @staticmethod
    def __confirmed(message: dict, status: int, receipt: object) -> bool:
        return (isinstance(receipt, dict) and receipt.get("status") == "stored"
                and receipt.get("persisted") is True
                and receipt.get("event_id") == message["event_id"]
                and receipt.get("room_id") == message["envelope"]["payload"]["room_id"]
                and receipt.get("topic") == message["topic"]
                and receipt.get("event_created") is (status == 201)
                and type(receipt.get("state_updated")) is bool)


class RetryWorker:
    """Callback for CSRC's shared Scheduler; applies bounded retry backoff."""

    def __init__(self, buffer: SQLiteBuffer, uploader: AzureUploader, stop_event: Event,
                 *, poll_seconds: float = 5, batch_size: int = 10,
                 clock: Callable[[], float] = time.monotonic) -> None:
        if not math.isfinite(poll_seconds) or poll_seconds <= 0 or poll_seconds > 300:
            raise ValueError("poll_seconds must be in (0, 300]")
        if type(batch_size) is not int or batch_size < 1:
            raise ValueError("batch_size must be a positive integer")
        self.__buffer = buffer
        self.__uploader = uploader
        self.__stop_event = stop_event
        self.__poll_seconds = poll_seconds
        self.__batch_size = batch_size
        self.__clock = clock
        self.__next_attempt = 0.0
        self.__delay = 0.0

    def tick(self) -> None:
        if self.__stop_event.is_set() or self.__clock() < self.__next_attempt:
            return
        failed = False
        for message in self.__buffer.pending(self.__batch_size):
            if self.__stop_event.is_set():
                break
            result = self.__uploader.upload(message)
            if result in ("retry", "authentication"):
                failed = True
                break
        self.__delay = (min(300, max(self.__poll_seconds, self.__delay * 2))
                        if failed else 0.0)
        self.__next_attempt = self.__clock() + self.__delay
