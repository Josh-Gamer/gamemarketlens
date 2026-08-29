"""Distinct Session-factory families for separated PostgreSQL capabilities."""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.session import (
    create_postgresql_session_factory,
)


class AuthenticatedPostgresqlSessionFactory:
    __slots__ = ("_session_factory",)

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def __call__(self) -> Session:
        return self._session_factory()

    def __repr__(self) -> str:
        return "AuthenticatedPostgresqlSessionFactory()"


class PreAuthPostgresqlSessionFactory:
    __slots__ = ("_session_factory",)

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def __call__(self) -> Session:
        return self._session_factory()

    def __repr__(self) -> str:
        return "PreAuthPostgresqlSessionFactory()"


class AuthPostgresqlSessionFactory:
    __slots__ = ("_session_factory",)

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def __call__(self) -> Session:
        return self._session_factory()

    def __repr__(self) -> str:
        return "AuthPostgresqlSessionFactory()"


class OperatorPostgresqlSessionFactory:
    __slots__ = ("_session_factory",)

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def __call__(self) -> Session:
        return self._session_factory()

    def __repr__(self) -> str:
        return "OperatorPostgresqlSessionFactory()"


@dataclass(frozen=True, slots=True)
class PostgresqlSecuritySessionFactories:
    authenticated: AuthenticatedPostgresqlSessionFactory = field(repr=False)
    pre_auth: PreAuthPostgresqlSessionFactory = field(repr=False)
    auth: AuthPostgresqlSessionFactory = field(repr=False)
    operator: OperatorPostgresqlSessionFactory = field(repr=False)

    def __repr__(self) -> str:
        return "PostgresqlSecuritySessionFactories()"


def create_postgresql_security_session_factories(
    authenticated_engine: Engine,
    pre_auth_engine: Engine,
    auth_engine: Engine,
    operator_engine: Engine,
) -> PostgresqlSecuritySessionFactories:
    """Create four lazy Session families over four caller-owned Engines."""

    engines = (
        authenticated_engine,
        pre_auth_engine,
        auth_engine,
        operator_engine,
    )
    if len({id(engine) for engine in engines}) != len(engines):
        raise PersistenceValidationError()
    return PostgresqlSecuritySessionFactories(
        authenticated=AuthenticatedPostgresqlSessionFactory(
            create_postgresql_session_factory(authenticated_engine)
        ),
        pre_auth=PreAuthPostgresqlSessionFactory(
            create_postgresql_session_factory(pre_auth_engine)
        ),
        auth=AuthPostgresqlSessionFactory(
            create_postgresql_session_factory(auth_engine)
        ),
        operator=OperatorPostgresqlSessionFactory(
            create_postgresql_session_factory(operator_engine)
        ),
    )
