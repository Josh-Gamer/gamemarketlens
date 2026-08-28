"""Secret-safe PostgreSQL URL validation."""

from pydantic import SecretStr
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

POSTGRESQL_DRIVER = "postgresql+psycopg"


class PostgresqlConfigurationError(ValueError):
    """Report a bounded PostgreSQL configuration category without secret data."""


def parse_postgresql_url(database_url: SecretStr) -> URL:
    """Parse one explicit synchronous psycopg URL without exposing its value."""

    try:
        url = make_url(database_url.get_secret_value())
    except (ArgumentError, TypeError, ValueError):
        raise PostgresqlConfigurationError("Malformed PostgreSQL URL.") from None

    if url.drivername != POSTGRESQL_DRIVER:
        raise PostgresqlConfigurationError(
            f"PostgreSQL URL driver must be {POSTGRESQL_DRIVER}."
        )
    if not url.username:
        raise PostgresqlConfigurationError("PostgreSQL URL requires a username.")
    if not url.database:
        raise PostgresqlConfigurationError("PostgreSQL URL requires a database name.")
    return url
