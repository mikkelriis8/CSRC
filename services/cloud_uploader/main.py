from __future__ import annotations

import argparse
import logging
import os
import signal
from threading import Event

from CSRC.scheduler import Scheduler
from services.cloud_uploader.azure_uploader import AzureUploader, RetryWorker
from services.cloud_uploader.sqlite_buffer import SQLiteBuffer

LOGGER = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description="CSRC cloud uploader")
    parser.add_argument("role", choices=("consumer", "uploader"))
    args = parser.parse_args()
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    shutdown = Event()

    def request_shutdown(_signum, _frame):
        shutdown.set()

    signal.signal(signal.SIGINT, request_shutdown)
    signal.signal(signal.SIGTERM, request_shutdown)
    buffer = SQLiteBuffer(os.getenv("CLOUD_BUFFER_PATH", "data/cloud/mqtt_buffer.db"))
    if args.role == "consumer":
        from services.cloud_uploader.cloud_consumer import CloudConsumer
        service = CloudConsumer(buffer)
    else:
        uploader = AzureUploader.from_environment(buffer)
        buffer.initialize()
        interval = float(os.getenv("CLOUD_RETRY_INTERVAL_SECONDS", "5"))
        worker = RetryWorker(buffer, uploader, shutdown, poll_seconds=interval,
                             batch_size=int(os.getenv("CLOUD_BATCH_SIZE", "10")))
        service = Scheduler(interval_seconds=interval, callback=worker.tick, name="cloud-retry-scheduler")
    LOGGER.info("Starting CSRC cloud %s", args.role)
    try:
        service.start()
        shutdown.wait()
    finally:
        service.stop()
        LOGGER.info("Stopped CSRC cloud %s", args.role)


if __name__ == "__main__":
    main()
