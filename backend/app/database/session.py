"""One engine per process, one short-lived session per request."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import BACKEND_DIR, get_settings
from app.models.tables import Base


def make_engine(database_url: str) -> Engine:
    url = make_url(database_url)
    connect_args = {}
    if url.get_backend_name() == "sqlite":
        connect_args = {"check_same_thread": False, "timeout": 10}
        # Anchor "./messmate.db" to backend/, so starting the server from another
        # folder does not quietly create a second, empty database.
        if url.database and url.database != ":memory:":
            url = url.set(database=str((BACKEND_DIR / url.database).resolve()))
    engine = create_engine(url, connect_args=connect_args)

    if url.get_backend_name() == "sqlite":

        @event.listens_for(engine, "connect")
        def _pragmas(dbapi_connection, _record):
            # WAL lets the admin dashboard read while a student's complaint is written.
            dbapi_connection.execute("PRAGMA journal_mode=WAL")

    return engine


@lru_cache
def get_engine() -> Engine:
    return make_engine(get_settings().database_url)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def init_db() -> None:
    """Create any missing tables. Existing tables and rows are left alone."""
    Base.metadata.create_all(get_engine())


def get_db() -> Iterator[Session]:
    """FastAPI dependency. Anything not committed is rolled back on close."""
    with get_session_factory()() as db:
        yield db
