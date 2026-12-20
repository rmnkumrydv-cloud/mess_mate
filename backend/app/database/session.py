"""One engine per process, one short-lived session per request."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import BACKEND_DIR, get_settings
from app.models.tables import Base


def make_engine(database_url: str) -> Engine:
    url = make_url(database_url)
    if url.get_backend_name() in ("postgresql", "postgres"):
        return create_engine(
            # Hosts hand out "postgres://" or "postgresql://". Both mean this driver.
            url.set(drivername="postgresql+psycopg"),
            # A hosted database sleeps and drops idle connections. Check before use.
            pool_pre_ping=True,
            # Connection poolers in front of PostgreSQL do not keep prepared statements.
            connect_args={"prepare_threshold": None, "connect_timeout": 15},
        )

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
    engine = get_engine()
    _upgrade(engine)
    Base.metadata.create_all(engine)


def _upgrade(engine: Engine) -> None:
    """create_all adds missing tables but never changes one, so databases made by
    earlier versions need these two steps. More than this would call for Alembic."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    with engine.begin() as connection:
        if "complaints" in tables:
            columns = {column["name"] for column in inspector.get_columns("complaints")}
            if "dish" not in columns:
                connection.execute(text("ALTER TABLE complaints ADD COLUMN dish VARCHAR(80)"))
        if "drafts" in tables:
            rules = " ".join(c["sqltext"] for c in inspector.get_check_constraints("drafts"))
            if "praise" not in rules:
                # Changing a CHECK is not possible in SQLite. Drafts only matter for a few minutes, so
                # dropping the table loses at most a question nobody has answered yet.
                connection.execute(text("DROP TABLE drafts"))


def get_db() -> Iterator[Session]:
    """FastAPI dependency. Anything not committed is rolled back on close."""
    with get_session_factory()() as db:
        yield db
