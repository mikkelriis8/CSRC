from __future__ import annotations

import logging
import os
import signal
from threading import Event

from services.notification.notification_service import NotificationService

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
LOGGER = logging.getLogger(__name__)
_SHUTDOWN = Event()


def _request_shutdown(_signum, _frame) -> None:
    _SHUTDOWN.set()


def main() -> None:
    signal.signal(signal.SIGINT, _request_shutdown)
    signal.signal(signal.SIGTERM, _request_shutdown)
    service = NotificationService()
    LOGGER.info("Starting CSRC Notification Service...")
    try:
        service.start()
        LOGGER.info("CSRC Notification Service running")
        _SHUTDOWN.wait()
    finally:
        service.stop()
        LOGGER.info("CSRC Notification Service stopped")


if __name__ == "__main__":
    main()
