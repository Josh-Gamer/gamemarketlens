from __future__ import annotations

import ast
import inspect
import re
from pathlib import Path
from typing import cast

import psycopg
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pydantic import SecretStr
from pytest import MonkeyPatch
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

import game_market_intel.storage.postgresql as postgresql
import game_market_intel.storage.postgresql.engine as engine_module
import game_market_intel.storage.postgresql.session as session_module
from game_market_intel.api.app import create_app
from game_market_intel.config import AppSettings
from game_market_intel.storage.postgresql import (
    POSTGRESQL_DRIVER,
    POSTGRESQL_METADATA,
    POSTGRESQL_SCHEMA,
    ApplicationSessionRow,
    AuthenticationControlStateRow,
    AutomaticReportArtifactRow,
    AutomaticReportRow,
    ExternalIdentityRow,
    OidcAuthorizationAttemptRow,
    PostgresqlBase,
    PostgresqlConfigurationError,
    SecurityAuditEventRow,
    UserRow,
    create_postgresql_engine,
    create_postgresql_session_factory,
    parse_postgresql_url,
)
from tools.verification.postgresql_foundation import (
    EXPECTED_ALEMBIC_HEAD,
    EXPECTED_REVISION_COUNT,
)


def _secret_url(value: str) -> SecretStr:
    return SecretStr(value)


def test_current_foundation_revision_inventory_is_g17ai() -> None:
    assert EXPECTED_ALEMBIC_HEAD == "g17ai0012"
    assert EXPECTED_REVISION_COUNT == 12


def test_metadata_foundation_has_exact_account_tables_and_is_deterministic() -> None:
    assert POSTGRESQL_SCHEMA == "gmi"
    assert POSTGRESQL_METADATA.schema == "gmi"
    assert set(POSTGRESQL_METADATA.tables) == {
        "gmi.application_sessions",
        "gmi.authentication_control_state",
        "gmi.automatic_report_artifacts",
        "gmi.automatic_reports",
        "gmi.external_identities",
        "gmi.oidc_authorization_attempts",
        "gmi.security_audit_events",
        "gmi.users",
    }
    assert {mapper.class_ for mapper in PostgresqlBase.registry.mappers} == {
        ApplicationSessionRow,
        AuthenticationControlStateRow,
        AutomaticReportArtifactRow,
        AutomaticReportRow,
        ExternalIdentityRow,
        OidcAuthorizationAttemptRow,
        SecurityAuditEventRow,
        UserRow,
    }
    assert PostgresqlBase.metadata is POSTGRESQL_METADATA
    assert POSTGRESQL_METADATA.naming_convention == {
        "ix": "ix_%(column_0_label)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    }
    assert (
        sum(len(table.columns) for table in POSTGRESQL_METADATA.tables.values()) == 107
    )
    session_indexes = POSTGRESQL_METADATA.tables["gmi.application_sessions"].indexes
    assert {index.name for index in session_indexes} >= {
        "ix_application_sessions_user_active_order"
    }


def test_postgresql_package_does_not_import_current_runtime_models() -> None:
    package_root = Path(inspect.getfile(PostgresqlBase)).parent
    source = "\n".join(
        path.read_text(encoding="utf-8") for path in sorted(package_root.glob("*.py"))
    )

    forbidden = (
        "game_market_intel.storage.report_history_local_json",
        "game_market_intel.storage.report_history_models",
        "game_market_intel.storage.models",
        "game_market_intel.storage.continuity_models",
        "game_market_intel.services",
        "game_market_intel.api",
    )
    imports: set[str] = set()
    for path in sorted(package_root.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                assert node.level == 0
                module = node.module or ""
                imports.add(module)
                imports.update(f"{module}.{alias.name}" for alias in node.names)
    assert "game_market_intel.storage.postgresql.report_history_models" in imports
    assert not any(
        name == prefix or name.startswith(prefix + ".")
        for name in imports
        for prefix in forbidden
    )
    assert "FastAPI" not in source
    assert not hasattr(postgresql, "InvitationRow")
    assert not hasattr(postgresql, "PostgresqlInvitationRepository")
    assert "InvitationRow" not in postgresql.__all__
    assert "PostgresqlInvitationRepository" not in postgresql.__all__


def test_parse_postgresql_url_accepts_exact_sync_driver_and_socket_form() -> None:
    url = parse_postgresql_url(
        _secret_url(
            "postgresql+psycopg://unit_user@/unit_database?application_name=unit"
        )
    )

    assert url.drivername == POSTGRESQL_DRIVER
    assert url.username == "unit_user"
    assert url.password is None
    assert url.host is None
    assert url.database == "unit_database"
    assert url.query == {"application_name": "unit"}


@pytest.mark.parametrize(
    "value",
    (
        "postgresql://unit_user@/unit_database",
        "postgresql+psycopg2://unit_user@/unit_database",
        "postgresql+asyncpg://unit_user@/unit_database",
        "sqlite:///unit_database",
        "mysql+pymysql://unit_user@/unit_database",
    ),
)
def test_parse_postgresql_url_rejects_other_drivers(value: str) -> None:
    with pytest.raises(
        PostgresqlConfigurationError,
        match=re.escape(POSTGRESQL_DRIVER),
    ):
        parse_postgresql_url(_secret_url(value))


@pytest.mark.parametrize(
    ("value", "message"),
    (
        ("postgresql+psycopg:///unit_database", "username"),
        ("postgresql+psycopg://unit_user@/", "database name"),
        ("not a database URL", "Malformed"),
    ),
)
def test_parse_postgresql_url_rejects_missing_or_malformed_values(
    value: str,
    message: str,
) -> None:
    with pytest.raises(PostgresqlConfigurationError, match=message):
        parse_postgresql_url(_secret_url(value))


def test_configuration_errors_never_expose_raw_secret() -> None:
    raw_marker = "postgresql+psycopg2://unit_user:raw-secret-marker@/unit_database"

    with pytest.raises(PostgresqlConfigurationError) as raised:
        parse_postgresql_url(_secret_url(raw_marker))

    assert raw_marker not in str(raised.value)
    assert "raw-secret-marker" not in str(raised.value)
    assert "unit_user" not in str(raised.value)


def test_engine_construction_does_not_connect_and_uses_bounded_pool(
    monkeypatch: MonkeyPatch,
) -> None:
    connect_calls = 0

    def fail_if_connected(*_args: object, **_kwargs: object) -> None:
        nonlocal connect_calls
        connect_calls += 1
        raise AssertionError("Engine construction attempted a connection.")

    monkeypatch.setattr(psycopg, "connect", fail_if_connected)
    url = parse_postgresql_url(
        _secret_url("postgresql+psycopg://unit_user@/unit_database")
    )

    engine = create_postgresql_engine(url)
    try:
        pool = engine.pool
        assert connect_calls == 0
        assert pool.size() == 5  # type: ignore[attr-defined]
        assert pool._max_overflow == 5  # type: ignore[attr-defined]
        assert pool._timeout == 30  # type: ignore[attr-defined]
        assert pool._recycle == 1800
        assert pool._pre_ping is True
        assert engine.hide_parameters is True
        assert engine.echo is False
    finally:
        engine.dispose()


def test_engine_factory_forwards_exact_construction_options(
    monkeypatch: MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}
    sentinel = cast(Engine, object())

    def fake_create_engine(url: object, **options: object) -> Engine:
        captured["url"] = url
        captured.update(options)
        return sentinel

    monkeypatch.setattr(engine_module, "create_engine", fake_create_engine)
    url = parse_postgresql_url(
        _secret_url("postgresql+psycopg://unit_user@/unit_database")
    )

    result = create_postgresql_engine(url)

    assert result is sentinel
    assert captured == {
        "url": url,
        "pool_pre_ping": True,
        "pool_size": 5,
        "max_overflow": 5,
        "pool_timeout": 30,
        "pool_recycle": 1800,
        "hide_parameters": True,
        "echo": False,
    }


def test_session_factory_uses_bounded_lifecycle_defaults() -> None:
    engine = create_postgresql_engine(
        parse_postgresql_url(
            _secret_url("postgresql+psycopg://unit_user@/unit_database")
        )
    )
    try:
        factory = create_postgresql_session_factory(engine)

        assert factory.kw["bind"] is engine
        assert factory.kw["autoflush"] is False
        assert factory.kw["expire_on_commit"] is False
    finally:
        engine.dispose()


def test_foundation_modules_own_no_global_engine_or_session() -> None:
    module_values = (*vars(engine_module).values(), *vars(session_module).values())

    assert not any(isinstance(value, Engine) for value in module_values)
    assert not any(isinstance(value, Session) for value in module_values)


def test_current_fastapi_composition_has_no_postgresql_import() -> None:
    app_path = Path(__file__).resolve().parents[2] / "src/game_market_intel/api/app.py"
    source = app_path.read_text(encoding="utf-8")

    assert "storage.postgresql" not in source
    assert "GMI_DATABASE_URL" not in source


def test_current_fastapi_ignores_valid_unreachable_database_setting(
    monkeypatch: MonkeyPatch,
) -> None:
    engine_constructions = 0
    connection_attempts = 0

    def reject_engine_construction(*_args: object, **_kwargs: object) -> None:
        nonlocal engine_constructions
        engine_constructions += 1
        raise AssertionError("Current FastAPI constructed a PostgreSQL Engine.")

    def reject_connection(*_args: object, **_kwargs: object) -> None:
        nonlocal connection_attempts
        connection_attempts += 1
        raise AssertionError("Current FastAPI attempted a PostgreSQL connection.")

    monkeypatch.setattr(engine_module, "create_engine", reject_engine_construction)
    monkeypatch.setattr(psycopg, "connect", reject_connection)
    settings = AppSettings(
        database_url=SecretStr(
            "postgresql+psycopg://unit_user@unreachable.invalid/unit_database"
        ),
        _env_file=None,
    )  # type: ignore[call-arg]

    backend = create_app(settings=settings)
    with TestClient(backend) as client:
        capabilities = client.get("/api/health").json()["data"]["capabilities"]
    operations = {
        (method, route.path)
        for route in backend.routes
        if isinstance(route, APIRoute)
        for method in (route.methods or ())
    }

    assert len(operations) == 30
    assert len(capabilities) == 30
    assert engine_constructions == 0
    assert connection_attempts == 0
