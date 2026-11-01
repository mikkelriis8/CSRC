from __future__ import annotations

import logging
import os
import signal
from threading import Event

from services.lab_controller.lab_controller import LabController


logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
LOGGER = logging.getLogger(__name__)

_shutdown_requested = Event()


def _request_shutdown(signum, frame) -> None:
    LOGGER.info("Shutdown requested")
    _shutdown_requested.set()


def main() -> None:
    signal.signal(signal.SIGINT, _request_shutdown)
    signal.signal(signal.SIGTERM, _request_shutdown)

    controller = LabController()

    LOGGER.info("Starting CSRC Lab Controller...")

    try:
        controller.start()
        LOGGER.info("CSRC Lab Controller is running.")
        _shutdown_requested.wait()
    finally:
        controller.stop()
        LOGGER.info("CSRC Lab Controller stopped.")


if __name__ == "__main__":
    main()
