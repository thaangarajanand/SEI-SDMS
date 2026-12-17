"""Shared Flask extensions for SEI-SDIS."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, cast
from flask import Flask, current_app
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase
from flask_sqlalchemy import SQLAlchemy


class Base(DeclarativeBase):
    if TYPE_CHECKING:
        query: ClassVar[Any]

        def __init__(self, **kwargs: Any) -> None: ...


class _TypedSQLAlchemy(SQLAlchemy):
    if TYPE_CHECKING:
        Model: type[Base]  # pyrefly: ignore[bad-override-mutable-attribute]

        def __init__(self, *args: Any, **kwargs: Any) -> None: ...


db = _TypedSQLAlchemy(model_class=Base)


def get_current_app() -> Flask:
    """Return the underlying Flask app instance from LocalProxy."""
    return cast(Flask, cast(Any, current_app)._get_current_object())


@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection, _connection_record):
    """Enable foreign keys and WAL mode for SQLite reliability."""
    module_name = type(dbapi_connection).__module__
    if "sqlite3" in module_name:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()
