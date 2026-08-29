from __future__ import annotations

from typing import cast
from unittest.mock import Mock

import pytest
from sqlalchemy.engine import URL, Engine
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.engine import create_postgresql_engine
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
    AuthPostgresqlSessionFactory,
    OperatorPostgresqlSessionFactory,
    PostgresqlSecuritySessionFactories,
    PreAuthPostgresqlSessionFactory,
    create_postgresql_security_session_factories,
)


def _engine(label: str) -> Engine:
    return create_postgresql_engine(
        URL.create(
            "postgresql+psycopg",
            username=label,
            password="private-marker",
            host="127.0.0.1",
            port=1,
            database="unreachable",
        )
    )


def test_factory_construction_is_no_connect_and_types_are_distinct() -> None:
    engines = (
        _engine("authenticated"),
        _engine("preauth"),
        _engine("auth"),
        _engine("operator"),
    )
    try:
        factories = create_postgresql_security_session_factories(*engines)

        assert isinstance(factories, PostgresqlSecuritySessionFactories)
        assert type(factories.authenticated) is AuthenticatedPostgresqlSessionFactory
        assert type(factories.pre_auth) is PreAuthPostgresqlSessionFactory
        assert type(factories.auth) is AuthPostgresqlSessionFactory
        assert type(factories.operator) is OperatorPostgresqlSessionFactory
        assert len({id(engine.pool) for engine in engines}) == 4
    finally:
        for engine in engines:
            engine.dispose()


def test_same_engine_reuse_is_rejected_before_session_creation() -> None:
    authenticated = _engine("authenticated")
    pre_auth = _engine("preauth")
    operator = _engine("operator")
    try:
        with pytest.raises(PersistenceValidationError):
            create_postgresql_security_session_factories(
                authenticated,
                pre_auth,
                authenticated,
                operator,
            )
    finally:
        authenticated.dispose()
        pre_auth.dispose()
        operator.dispose()


def test_each_wrapper_calls_only_its_own_sessionmaker() -> None:
    sessions = tuple(Mock(spec=Session) for _ in range(4))
    makers = tuple(Mock(return_value=session) for session in sessions)
    wrappers = (
        AuthenticatedPostgresqlSessionFactory(cast(sessionmaker[Session], makers[0])),
        PreAuthPostgresqlSessionFactory(cast(sessionmaker[Session], makers[1])),
        AuthPostgresqlSessionFactory(cast(sessionmaker[Session], makers[2])),
        OperatorPostgresqlSessionFactory(cast(sessionmaker[Session], makers[3])),
    )

    assert tuple(wrapper() for wrapper in wrappers) == sessions
    for maker in makers:
        maker.assert_called_once_with()


def test_representations_expose_no_engine_sessionmaker_or_url_detail() -> None:
    maker = cast(sessionmaker[Session], Mock())
    bundle = PostgresqlSecuritySessionFactories(
        AuthenticatedPostgresqlSessionFactory(maker),
        PreAuthPostgresqlSessionFactory(maker),
        AuthPostgresqlSessionFactory(maker),
        OperatorPostgresqlSessionFactory(maker),
    )

    rendered = " ".join(
        repr(value)
        for value in (
            bundle,
            bundle.authenticated,
            bundle.pre_auth,
            bundle.auth,
            bundle.operator,
        )
    ).lower()
    assert "postgresql+psycopg://" not in rendered
    assert "private-marker" not in rendered
    assert "sessionmaker" not in rendered
