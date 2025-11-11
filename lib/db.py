import os, sqlite3
from pathlib import Path

_BASE_DIR = Path(__file__).resolve().parent.parent
_DEFAULT_DB_PATH = _BASE_DIR / "data" / "database.db"
DB_PATH = os.environ.get("PDFINSIEME_DB_PATH", str(_DEFAULT_DB_PATH))

def set_db_path(path: str):
    global DB_PATH
    if path:
        DB_PATH = path

def get_db_path():
    return DB_PATH or str(_DEFAULT_DB_PATH)

def db():
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    return conn

def _column_exists(con, table, col):
    rows = con.execute(f"PRAGMA table_info({table})").fetchall()
    return any(r["name"] == col for r in rows)

def init_db():
    with db() as con:
        con.execute("""
        CREATE TABLE IF NOT EXISTS rooms (
            room TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL
        )
        """)
        if not _column_exists(con, "rooms", "guest_enabled"):
            con.execute("ALTER TABLE rooms ADD COLUMN guest_enabled INTEGER NOT NULL DEFAULT 0")
        con.execute("""
        CREATE TABLE IF NOT EXISTS timers (
            room TEXT PRIMARY KEY,
            running INTEGER NOT NULL DEFAULT 0,
            start_ts REAL,
            elapsed_ms INTEGER NOT NULL DEFAULT 0
        )""")
