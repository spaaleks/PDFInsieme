import argparse
import os

from dotenv import load_dotenv
from flask import Flask
from flask_socketio import SocketIO

from lib.db import init_db, set_db_path
from lib.sockets import register_socketio_handlers
from routes import register_blueprints

load_dotenv(os.environ.get("PDFINSIEME_ENV"))

ALLOWED_EXTENSIONS = {"pdf"}
DEFAULT_DATA_ROOT = "data"


def resolve_data_root(explicit: str | None = None) -> str:
    for candidate in (
        explicit,
        os.environ.get("PDFINSIEME_DATA_ROOT"),
        os.environ.get("UPLOAD_ROOT"),
        DEFAULT_DATA_ROOT,
    ):
        if candidate:
            return os.path.abspath(candidate)
    return os.path.abspath(DEFAULT_DATA_ROOT)


def resolve_db_path(explicit: str | None = None, data_root: str | None = None) -> str:
    if explicit:
        return os.path.abspath(explicit)

    env_value = os.environ.get("PDFINSIEME_DB_PATH")
    if env_value:
        return os.path.abspath(env_value)

    base = data_root or resolve_data_root()
    return os.path.abspath(os.path.join(base, "database.db"))


def resolve_port(explicit: int | None = None) -> int:
    if explicit:
        return explicit
    return int(os.environ.get("PORT", "14341"))


def resolve_async_mode() -> str:
    mode = os.environ.get("SOCKETIO_ASYNC_MODE", "eventlet")
    if mode == "eventlet":
        try:
            __import__("eventlet")
        except ImportError as exc:
            raise RuntimeError(
                "Eventlet is required for the production Socket.IO server. "
                "Either install eventlet or set SOCKETIO_ASYNC_MODE=threading."
            ) from exc
    return mode


def should_log_eventlet() -> bool:
    return os.environ.get("SOCKETIO_LOG_OUTPUT", "true").strip().lower() not in {"0", "false", "no"}


def create_app(data_root: str | None = None, db_path: str | None = None):
    resolved_data_root = resolve_data_root(data_root)
    resolved_db_path = resolve_db_path(db_path, resolved_data_root)
    set_db_path(resolved_db_path)

    os.makedirs(resolved_data_root, exist_ok=True)
    db_dir = os.path.dirname(resolved_db_path)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    app = Flask(__name__)
    max_mb = int(os.environ.get("MAX_CONTENT_MB", "64"))
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev")
    app.config["UPLOAD_ROOT"] = resolved_data_root
    app.config["ALLOWED_EXTENSIONS"] = ALLOWED_EXTENSIONS
    app.config["MAX_CONTENT_LENGTH"] = max_mb * 1024 * 1024
    app.config["DB_PATH"] = resolved_db_path

    init_db()

    async_mode = resolve_async_mode()
    socketio = SocketIO(app, cors_allowed_origins="*", async_mode=async_mode)
    app.extensions["socketio"] = socketio
    app.config["SOCKETIO_LOG_OUTPUT"] = should_log_eventlet()

    register_blueprints(app)
    register_socketio_handlers(socketio)

    return app, socketio


def build_arg_parser():
    parser = argparse.ArgumentParser(description="Run the PDFInsieme development server.")
    parser.add_argument("--env-file", help="Path to a .env file to load before starting the server.")
    parser.add_argument("--port", type=int, help="Port for the HTTP server (overrides PORT env var).")
    parser.add_argument("--data-root", help="Directory for uploads and room data.")
    parser.add_argument("--db-path", help="Path to the SQLite database file.")
    return parser


if __name__ == "__main__":
    args = build_arg_parser().parse_args()
    if args.env_file:
        load_dotenv(args.env_file, override=True)

    app, socketio = create_app(data_root=args.data_root, db_path=args.db_path)
    port = resolve_port(args.port)

    run_kwargs = {}
    if socketio.async_mode == "eventlet":
        run_kwargs["log_output"] = app.config.get("SOCKETIO_LOG_OUTPUT", True)

    host = os.environ.get("APP_HOST", "0.0.0.0")
    socketio.run(app, host=host, port=port, **run_kwargs)
