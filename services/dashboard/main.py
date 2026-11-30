from __future__ import annotations

import logging
import os
import signal
from threading import Event, Thread

from werkzeug.serving import WSGIRequestHandler, make_server

from services.dashboard.dashboard_service import DashboardService
from services.dashboard.digital_twin_store import DigitalTwinStore
from services.dashboard.lab_service import LabService
from services.dashboard.lab_store import LabStore
from services.dashboard.web_app import create_app


logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
LOGGER = logging.getLogger(__name__)

_shutdown_requested = Event()


class DashboardRequestHandler(WSGIRequestHandler):
    def log_request(self, code: str | int = "-", size: str | int = "-") -> None:
        if self.headers.get("X-CSRC-Auto-Refresh") == "1":
            return

        super().log_request(code, size)


def _request_shutdown(signum, frame) -> None:
    LOGGER.info("Shutdown requested")
    _shutdown_requested.set()


def main() -> None:
    signal.signal(signal.SIGINT, _request_shutdown)
    signal.signal(signal.SIGTERM, _request_shutdown)

    host = os.environ.get("DASHBOARD_HOST", "0.0.0.0")
    port = int(os.environ.get("DASHBOARD_PORT", 8080))

    store = DigitalTwinStore()
    lab_store = LabStore()

    dashboard_service = DashboardService(store=store)
    lab_service = LabService(store=lab_store)

    app = create_app(store=store, lab_store=lab_store, lab_service=lab_service)

    server = make_server(host, port, app, threaded=True, request_handler=DashboardRequestHandler)
    server_thread = Thread(target=server.serve_forever, name="dashboard-http", daemon=True)

    LOGGER.info("Starting CSRC Dashboard on %s:%d...", host, port)

    try:
        dashboard_service.start()
        lab_service.start()
        server_thread.start()
        LOGGER.info("CSRC Dashboard is running.")
        _shutdown_requested.wait()
    finally:
        server.shutdown()
        server_thread.join(timeout=5.0)
        lab_service.stop()
        dashboard_service.stop()
        LOGGER.info("CSRC Dashboard stopped.")


if __name__ == "__main__":
    main()
