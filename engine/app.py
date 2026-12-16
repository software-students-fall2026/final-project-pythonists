"""Flask entry point for the Albert Planner engine."""

import os

from flask import Flask
from pymongo import MongoClient
from werkzeug.exceptions import HTTPException

from audit.routes import audit
from scheduler.routes import scheduler


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        MONGO_URI=os.getenv("MONGO_URI", "mongodb://localhost:27017"),
        MONGO_DB=os.getenv("MONGO_DB", "albert_planner"),
    )
    if config:
        app.config.update(config)

    client = MongoClient(app.config["MONGO_URI"], connect=False, serverSelectionTimeoutMS=5000)
    app.extensions["mongo_db"] = client[app.config["MONGO_DB"]]
    app.register_blueprint(audit)
    app.register_blueprint(scheduler)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.errorhandler(HTTPException)
    def json_error(error):
        response = error.get_response()
        response.data = app.json.dumps({"error": error.description})
        response.content_type = "application/json"
        return response

    return app
