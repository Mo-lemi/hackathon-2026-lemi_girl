"""SQLite storage for intake records (one table, columns built from the config).

The database file lives in data/ (gitignored). On Streamlit Cloud it is wiped when the app
restarts, which is fine for a demo: it is refilled with mock data on the next run.
"""
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from core.mock_data import generate_records

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "intake.db"
BASE_COLUMNS = {"cfn": "TEXT", "org": "TEXT", "intake_date": "TEXT"}
SAFE_NAME = re.compile(r"^[a-z_][a-z0-9_]*$")  # field names go into SQL, so only allow these


def expected_columns(intake_cfg):
    """Column name -> SQL type, from the config."""
    columns = dict(BASE_COLUMNS)
    for field in intake_cfg["fields"]:
        name = field["name"]
        if not SAFE_NAME.match(name):
            raise ValueError(f"Field name {name!r} must be lowercase letters, digits and _ only")
        columns[name] = "INTEGER" if field["type"] == "number" else "TEXT"
    return columns


@contextmanager
def _connect():
    """Open the database, commit if all went well, and always close it (Windows locks open files)."""
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        with conn:  # commits on success, rolls back on error
            yield conn
    finally:
        conn.close()


def init_db(intake_cfg, key, mock_rows=400):
    """Create the table if needed and fill it with mock data if it is empty.

    If the config changed since the table was made (new fields, e.g. the real DSD fields, or
    organisations that are no longer in the list), the demo table is dropped and rebuilt with
    fresh mock data.
    """
    columns = expected_columns(intake_cfg)
    with _connect() as conn:
        existing = [row[1] for row in conn.execute("PRAGMA table_info(records)")]
        rebuild = existing and existing[1:] != list(columns)  # existing[0] is the id column
        if existing and not rebuild:
            stored_orgs = {row[0] for row in conn.execute("SELECT DISTINCT org FROM records")}
            rebuild = bool(stored_orgs - set(intake_cfg["orgs"]))
        if rebuild:
            conn.execute("DROP TABLE records")
        column_sql = ", ".join(f"{name} {sql_type}" for name, sql_type in columns.items())
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS records (id INTEGER PRIMARY KEY AUTOINCREMENT, {column_sql})"
        )
        if conn.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 0:
            mock = generate_records(intake_cfg, key, n=mock_rows)
            mock.to_sql("records", conn, if_exists="append", index=False)


def load_records():
    with _connect() as conn:
        return pd.read_sql("SELECT * FROM records", conn)


def add_record(intake_cfg, record):
    """Insert one record (a dict). Only known columns are accepted; values use ? placeholders."""
    columns = expected_columns(intake_cfg)
    unknown = set(record) - set(columns)
    if unknown:
        raise ValueError(f"Unknown fields: {sorted(unknown)}")
    names = list(record)
    sql = f"INSERT INTO records ({', '.join(names)}) VALUES ({', '.join('?' * len(names))})"
    with _connect() as conn:
        conn.execute(sql, [record[n] for n in names])


def reset_db():
    """Delete the database file; the next init_db() refills it with mock data."""
    DB_PATH.unlink(missing_ok=True)
