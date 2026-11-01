from __future__ import annotations

import logging
import os
import signal
from threading import Event

from services.sensor_simulator.sensor_simulator import SensorSimulator

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
LOGGER = logging.getLogger(__name__)

_shutdown_requested = Event()


def _request_shutdown(signum, frame) -> None:
    LOGGER.info("Shutdown requested")
    _shutdown_requested.set()

def main() -> None:
    signal.signal(signal.SIGINT, _request_shutdown)
    signal.signal(signal.SIGTERM, _request_shutdown)

    LOGGER.info("Starting CSRC Sensor Simulator...")
    simulator = SensorSimulator()

    try:
        simulator.start()
        LOGGER.info("CSRC Sensor Simulator is running.")
        simulator.run(_shutdown_requested)
        _shutdown_requested.wait()
    finally:
        simulator.stop()
        LOGGER.info("CSRC Sensor Simulator stopped.")


if __name__ == "__main__":
    main()
