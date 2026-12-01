import os
import sqlite3
from pathlib import Path

from flask import Flask, jsonify, request
from flask_login import current_user
from sqlalchemy import event, text
from sqlalchemy.engine import Engine

from config import Config, BASE_DIR
from extensions import db, login_manager, csrf, socketio

from models import User

from backend.route_registry import register_routes

@event.listens_for(Engine, "connect")
def configure_sqlite(connection, record):

    if isinstance(connection, sqlite3.Connection):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.close()


@login_manager.user_loader
def load_user(user_id):

    try:
        user = db.session.get(User, int(user_id))

        if user and user.active:
            return user

        return None

    except (ValueError, TypeError):
        return None


def create_app(test_config=None):

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static"
    )

    app.config.from_object(Config)
    if test_config is not None:
        app.config.update(test_config)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    socketio.init_app(app)

    register_routes(app)

    for folder in [
        "database",
        "uploads/reports",
        "uploads/prescriptions",
        "uploads/documents",
        "uploads/profiles",
        "backups",
        "exports",
        "logs"
    ]:
        (BASE_DIR / folder).mkdir(
            parents=True,
            exist_ok=True
        )

    with app.app_context():
        db.create_all()

    from backend import socket_events
    initializer = getattr(socket_events, "register_socket_events", None)
    if callable(initializer):
        initializer(socketio)

    @app.route("/api/health")
    def health():

        db.session.execute(text("SELECT 1"))

        return jsonify({
            "application": "AyuSphere",
            "backend": "online",
            "database": "connected",
            "mode": "local-first"
        })

    @app.after_request
    def security_headers(response):

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"

        if current_user.is_authenticated:
            response.headers["Cache-Control"] = "no-store"

        return response

    @app.errorhandler(403)
    def forbidden(error):
        return "Access denied. Insufficient permissions.", 403

    @app.errorhandler(404)
    def not_found(error):
        return "Requested page was not found.", 404

    @app.errorhandler(413)
    def file_too_large(error):
        return "Uploaded file exceeds the allowed size.", 413

    return app


app = create_app()


if __name__ == "__main__":

    print("=" * 60)
    print("AYUSPHERE HEALTHCARE PLATFORM")
    print("=" * 60)
    print("Website: http://127.0.0.1:5000")
    print("Database: SQLite")
    print("AI Engine: Ollama")
    print("Automation: n8n")
    print("=" * 60)

    socketio.run(
        app,
        host=os.getenv("APP_HOST", "127.0.0.1"),
        port=int(os.getenv("APP_PORT", "5000")),
        debug=False,
        allow_unsafe_werkzeug=True
    )
