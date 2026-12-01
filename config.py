
import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

DATABASE_DIR = BASE_DIR / "database"
DATABASE_DIR.mkdir(exist_ok=True)

SECRET_FILE = DATABASE_DIR / ".secret_key"

if not SECRET_FILE.exists():
    SECRET_FILE.write_text(
        secrets.token_hex(32),
        encoding="utf-8"
    )


class Config:
    APP_NAME = os.getenv("APP_NAME", "AyuSphere")

    SECRET_KEY = os.getenv("SECRET_KEY") or (
        SECRET_FILE.read_text(encoding="utf-8").strip()
    )

    SQLALCHEMY_DATABASE_URI = (
        "sqlite:///" +
        (DATABASE_DIR / "ayusphere.db").as_posix()
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    SQLALCHEMY_ENGINE_OPTIONS = {
        "connect_args": {"timeout": 30}
    }

    UPLOAD_FOLDER = str(BASE_DIR / "uploads")
    EXPORT_FOLDER = str(BASE_DIR / "exports")
    BACKUP_FOLDER = str(BASE_DIR / "backups")

    MAX_CONTENT_LENGTH = (
        int(os.getenv("MAX_UPLOAD_MB", "20"))
        * 1024 * 1024
    )

    OLLAMA_URL = os.getenv(
        "OLLAMA_URL", "http://127.0.0.1:11434"
    )

    OLLAMA_MODEL = os.getenv(
        "OLLAMA_MODEL", "qwen3:1.7b"
    )

    OLLAMA_TIMEOUT = int(
        os.getenv("OLLAMA_TIMEOUT", "180")
    )

    N8N_URL = os.getenv(
        "N8N_URL", "http://127.0.0.1:5678"
    )

    TESSERACT_CMD = os.getenv("TESSERACT_CMD", "tesseract")
    OCR_LANG = os.getenv("OCR_LANG", "eng")

    DEFAULT_LANGUAGE = os.getenv("DEFAULT_LANGUAGE", "en")
    APP_TIMEZONE = os.getenv("APP_TIMEZONE", "Asia/Kolkata")

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    WTF_CSRF_ENABLED = True

    CLOUD_ENABLED = (
        os.getenv("CLOUD_ENABLED", "false").lower() == "true"
    )

    PWA_ENABLED = (
        os.getenv("PWA_ENABLED", "false").lower() == "true"
    )
