from __future__ import annotations

from dataclasses import asdict
from flask import Flask, jsonify, render_template

from services.dashboard.digital_twin_store import DigitalTwinStore


def create_app(store: DigitalTwinStore) -> Flask:
    app = Flask(__name__)

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.get("/api/rooms")
    def get_rooms():
        return jsonify([asdict(twin) for twin in store.get_all()])

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    return app
