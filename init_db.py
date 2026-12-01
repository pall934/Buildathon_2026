
from flask import Flask
from sqlalchemy import inspect, event
from sqlalchemy.engine import Engine
from config import Config
from extensions import db

import models


@event.listens_for(Engine, "connect")
def enable_sqlite_foreign_keys(connection, record):
    if connection.__class__.__module__.startswith("sqlite3"):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)


def initialize_database():
    with app.app_context():
        db.create_all()

        inspector = inspect(db.engine)
        tables = inspector.get_table_names()

        print("=" * 60)
        print("AYUSPHERE DATABASE INITIALIZATION")
        print("=" * 60)

        for table in sorted(tables):
            print("[READY]", table)

        print("-" * 60)
        print("Total tables:", len(tables))
        print("Database:", db.engine.url.database)
        print("Database initialized successfully.")
        print("=" * 60)


if __name__ == "__main__":
    initialize_database()
