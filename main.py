from __future__ import annotations

import logging
import os
import signal
from threading import Event

from CSRC.LogicController import LogicController

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
LOGGER = logging.getLogger(__name__)

_shutdown_requested = Event()


def _request_shutdown(signum, frame) -> None:
    LOGGER.info("Shutdown requested")
    _shutdown_requested.set()


def main() -> None:
    signal.signal(signal.SIGINT, _request_shutdown)
    signal.signal(signal.SIGTERM, _request_shutdown)

    LOGGER.info("Starting CSRC Logic Controller...")
    controller = LogicController()
    
    try:
        controller.start()
        LOGGER.info("CSRC Logic Controller is running.")

        while not _shutdown_requested.wait(timeout=1.0):
            pass
    finally:
        controller.stop()
        LOGGER.info("CSRC Logic Controller stopped.")


if __name__ == "__main__":
    main()
