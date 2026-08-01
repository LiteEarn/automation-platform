"""Database engine and session management.

Provides SQLAlchemy engine creation, session factory, and table
initialisation for the SQLite persistence layer.
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


_engine = None
_SessionLocal = None


def init_database(db_path: str = "storage/promotions.db") -> None:
    """Initialize the database engine and create all tables."""
    global _engine, _SessionLocal  # noqa: PLW0603

    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    url = f"sqlite:///{path.resolve()}"

    _engine = create_engine(url, echo=False, connect_args={"check_same_thread": False})

    @event.listens_for(_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=_engine)
    _ensure_schema_compat(_engine)
    _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)


def _ensure_schema_compat(engine) -> None:
    """Idempotently add columns introduced after the initial schema.

    ``create_all`` does not alter existing tables, so columns added by
    later stories are appended here when missing. Keeps pre-existing
    SQLite databases usable without a full migration tool.
    """
    inspector = inspect(engine)
    if "products" not in inspector.get_table_names():
        return

    existing = {column["name"] for column in inspector.get_columns("products")}
    statements: list[str] = []

    if "original_url" not in existing:
        statements.append(
            "ALTER TABLE products ADD COLUMN original_url TEXT NOT NULL DEFAULT ''"
        )
    if "store_url" not in existing:
        statements.append(
            "ALTER TABLE products ADD COLUMN store_url TEXT NOT NULL DEFAULT ''"
        )
    if "resolution_status" not in existing:
        statements.append(
            "ALTER TABLE products ADD COLUMN resolution_status VARCHAR(20) "
            "NOT NULL DEFAULT 'resolved'"
        )

    if statements:
        with engine.begin() as connection:
            for statement in statements:
                connection.execute(text(statement))


def init_db(db_path: str | None = None) -> None:
    """Create all tables. Accepts optional db_path override."""
    if db_path is not None:
        init_database(db_path)
    else:
        from app.core.config import get_settings
        settings = get_settings()
        init_database(settings.database.path)


def get_session_factory() -> sessionmaker[Session]:
    """Return (and lazily create) the session factory."""
    if _SessionLocal is None:
        raise RuntimeError("Database not initialized. Call init_database() first.")
    return _SessionLocal


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """Yield a session and ensure cleanup."""
    if _SessionLocal is None:
        raise RuntimeError("Database not initialized. Call init_database() first.")
    session = _SessionLocal()
    try:
        yield session
    finally:
        session.close()


def dispose_database() -> None:
    """Dispose of the engine. Useful for tests."""
    global _engine, _SessionLocal  # noqa: PLW0603
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None


def reset_engine() -> None:
    """Alias for dispose_database."""
    dispose_database()


def reset_database() -> None:
    """Alias for dispose_database."""
    dispose_database()
