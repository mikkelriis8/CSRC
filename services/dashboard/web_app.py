from __future__ import annotations

from dataclasses import asdict
from typing import Any
from flask import Flask, jsonify, render_template, request

from CSRC.lab.lab_config import LabConfig
from services.sensor_simulator.scenarios import AVAILABLE_SCENARIOS
from services.dashboard.digital_twin_store import DigitalTwinStore
from services.dashboard.lab_service import LabService
from services.dashboard.lab_store import LabStore



from services.dashboard.cloud_state_client import (
    CloudStateError,
    fetch_cloud_room_history,
)



def create_app(store: DigitalTwinStore, *, lab_store: LabStore | None = None, lab_service: LabService | None = None) -> Flask:
    app = Flask(__name__)


    @app.route("/")
    def index():
        return render_template("index.html")


    @app.route("/lab")
    def lab():
        return render_template("lab.html", scenarios=AVAILABLE_SCENARIOS)


    @app.get("/api/rooms")
    def get_rooms():
        return jsonify([asdict(twin) for twin in store.get_all()])



    @app.get("/api/cloud/rooms/111/history")
    def get_cloud_room_history():
        try:
            history_data = fetch_cloud_room_history()

        except CloudStateError as error:
            return jsonify({"error": str(error)}), 502

        return jsonify(history_data), 200


    @app.get("/api/lab/scenarios")
    def get_lab_scenarios():
        return jsonify(list(AVAILABLE_SCENARIOS))


    @app.post("/api/lab/sessions")
    def create_lab_session():
        service, _ = require_lab()
        payload = request.get_json(silent=True) or {}

        try:
            config = LabConfig.from_payload(payload.get("config"))
            session_id = service.create_session(config)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        return jsonify({"session_id": session_id}), 201


    @app.get("/api/lab/sessions/<session_id>")
    def get_lab_session(session_id: str):
        _, current_store = require_lab()
        snapshot = current_store.snapshot(session_id)

        if snapshot is None:
            return jsonify({"error": "Lab session not found"}), 404

        return jsonify(snapshot)


    @app.delete("/api/lab/sessions/<session_id>")
    def delete_lab_session(session_id: str):
        service, _ = require_lab()

        try:
            service.delete_session(session_id)
        except KeyError as exc:
            return jsonify({"error": str(exc)}), 404

        return jsonify({"status": "deleted"})

    @app.post("/api/lab/sessions/<session_id>/reset")
    def reset_lab_session(session_id: str):
        service, _ = require_lab()
        payload = request.get_json(silent=True) or {}

        try:
            config = LabConfig.from_payload(payload.get("config"))
            service.reset_session(session_id, config)
        except KeyError as exc:
            return jsonify({"error": str(exc)}), 404
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        return jsonify({"status": "reset"})


    @app.post("/api/lab/sessions/<session_id>/sensor")
    def update_lab_sensor(session_id: str):
        service, _ = require_lab()
        payload = request.get_json(silent=True) or {}
        sensor = payload.get("sensor")

        if not isinstance(sensor, str):
            return jsonify({"error": "sensor is required"}), 400
        if "value" not in payload:
            return jsonify({"error": "value is required"}), 400

        try:
            service.send_sensor(session_id, sensor, payload["value"])
        except KeyError as exc:
            return jsonify({"error": str(exc)}), 404
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        return jsonify({"status": "published"})


    @app.post("/api/lab/sessions/<session_id>/scenario")
    def control_lab_scenario(session_id: str):
        service, _ = require_lab()
        payload: dict[str, Any] = request.get_json(silent=True) or {}
        action = payload.get("action")

        try:
            if action == "stop":
                service.stop_scenario(session_id)
                return jsonify({"status": "stopping"})

            if action != "start":
                return jsonify({"error": "action must be 'start' or 'stop'"}), 400

            name = payload.get("name")
            if not isinstance(name, str) or name not in AVAILABLE_SCENARIOS:
                return jsonify({"error": "Unknown scenario"}), 400

            step_delay = _number(payload, "step_delay_seconds", 1.0, minimum=0.0)
            return_delay = _number(payload, "return_delay_seconds", 10.0, minimum=0.0)

            service.start_scenario(session_id, name, step_delay_seconds=step_delay, return_delay_seconds=return_delay)
        except KeyError as exc:
            return jsonify({"error": str(exc)}), 404
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        return jsonify({"status": "starting"})


    @app.get("/health")
    def health():
        return jsonify({"status": "ok"})


    def require_lab() -> tuple[LabService, LabStore]:
        if lab_service is None or lab_store is None:
            from flask import abort

            abort(503, description="Lab service is not configured")

        return lab_service, lab_store

    return app


def _number(payload: dict[str, Any], key: str, default: float, *, minimum: float) -> float:
    value = payload.get(key, default)

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{key} must be numeric")

    value = float(value)
    if value < minimum:
        raise ValueError(f"{key} must be at least {minimum}")

    return value
