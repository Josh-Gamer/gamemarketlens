"""Synchronous SQLAlchemy Engine construction without implicit connectivity."""

from sqlalchemy import create_engine
from sqlalchemy.engine import URL, Engine


def create_postgresql_engine(url: URL) -> Engine:
    """Construct the bounded PostgreSQL Engine; connectivity remains explicit."""

    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        pool_timeout=30,
        pool_recycle=1800,
        hide_parameters=True,
        echo=False,
    )
