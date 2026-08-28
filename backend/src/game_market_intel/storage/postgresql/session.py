"""Synchronous SQLAlchemy Session factory construction."""

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


def create_postgresql_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a caller-owned Session factory with deterministic lifecycle defaults."""

    return sessionmaker(
        bind=engine,
        class_=Session,
        autoflush=False,
        expire_on_commit=False,
    )
