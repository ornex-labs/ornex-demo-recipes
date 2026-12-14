"""Small SQLite helper. ``schema.sql`` is applied when a connection opens.

A table or a column that was added to ``schema.sql`` later also reaches a database that
already has data.
"""

import sqlite3
from pathlib import Path

from flask import Flask, current_app, g

SCHEMA = Path(__file__).with_name("schema.sql")


def init_app(app: Flask) -> None:
    app.teardown_appcontext(_close)


def rows(sql: str, *values: object) -> list[dict]:
    """Every matching row."""
    return [dict(row) for row in _connection().execute(sql, values)]


def row(sql: str, *values: object) -> dict | None:
    """The first matching row, or None."""
    found = _connection().execute(sql, values).fetchone()
    return dict(found) if found else None


def run(sql: str, *values: object) -> int:
    """Insert, update or delete, and save. Returns the id of an inserted row."""
    connection = _connection()
    with connection:
        return connection.execute(sql, values).lastrowid or 0


def _connection() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        schema = SCHEMA.read_text(encoding="utf-8")
        _add_new_columns(g.db, schema)
        g.db.executescript(schema)
    return g.db


def _add_new_columns(connection: sqlite3.Connection, schema: str) -> None:
    wanted = sqlite3.connect(":memory:")
    wanted.executescript(schema)
    tables = wanted.execute(
        "SELECT name, sql FROM sqlite_master WHERE type = 'table' AND sql LIKE 'CREATE TABLE%'"
    ).fetchall()
    for table, sql in tables:
        columns = _columns(wanted, table)
        if not _is_behind(connection, table, columns):
            continue
        # SQLite cannot add every kind of column, so the table is written again as a whole.
        connection.execute("PRAGMA foreign_keys = OFF")
        connection.execute("PRAGMA legacy_alter_table = ON")
        connection.execute("BEGIN IMMEDIATE")
        with connection:
            if _is_behind(connection, table, columns):  # Another request may have been faster.
                _rebuild(connection, table, sql, columns)
        connection.execute("PRAGMA legacy_alter_table = OFF")
        connection.execute("PRAGMA foreign_keys = ON")
    wanted.close()


def _columns(connection: sqlite3.Connection, table: str) -> dict[str, tuple]:
    return {column[1]: tuple(column) for column in connection.execute(f'PRAGMA table_info("{table}")')}


def _is_behind(connection: sqlite3.Connection, table: str, columns: dict) -> bool:
    there = _columns(connection, table)
    return bool(there) and not columns.keys() <= there.keys()


def _rebuild(connection: sqlite3.Connection, table: str, sql: str, columns: dict) -> None:
    there = _columns(connection, table)
    connection.execute(f'CREATE TABLE "{table}__new" {sql[sql.index("(") :]}')
    for name in there.keys() - columns.keys():  # Not in schema.sql any more; its data is kept.
        connection.execute(f'ALTER TABLE "{table}__new" ADD COLUMN "{name}" {there[name][2]}')
    copied = {f'"{name}"': f'"{name}"' for name in there}
    for name, (_, _, kind, required, default, _) in columns.items():
        if name not in there and required and default is None:
            number = any(word in kind.upper() for word in ("INT", "REAL", "NUM", "DEC", "BOOL"))
            copied[f'"{name}"'] = "0" if number else "''"
    names, values = ", ".join(copied), ", ".join(copied.values())
    connection.execute(  # The names come from schema.sql, not from a visitor.
        f'INSERT INTO "{table}__new" ({names}) SELECT {values} FROM "{table}"'  # noqa: S608  # nosec B608
    )
    connection.execute(f'DROP TABLE "{table}"')
    connection.execute(f'ALTER TABLE "{table}__new" RENAME TO "{table}"')


def _close(_: BaseException | None = None) -> None:
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()
