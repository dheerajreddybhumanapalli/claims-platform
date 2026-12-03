"""Database engine, session factory and declarative base.

The only thing that changes between local (SQLite) and AWS (RDS PostgreSQL) is the
``database_url`` string; every model uses portable column types so no code changes.
"""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Declarative base shared by every ORM model."""


def make_engine(database_url: str):
    """Build an engine. SQLite needs ``check_same_thread`` off for FastAPI/threads."""
    kwargs: dict = {}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(database_url, future=True, **kwargs)


def make_session_factory(engine) -> sessionmaker[Session]:
    """Session factory with ``expire_on_commit=False`` so ORM objects stay usable."""
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)


def init_db(engine) -> None:
    """Create tables. Alembic takes over in production; kept simple for v1."""
    Base.metadata.create_all(engine)


def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    """Context-manager helper yielding a session."""
    with factory() as session:
        yield session
