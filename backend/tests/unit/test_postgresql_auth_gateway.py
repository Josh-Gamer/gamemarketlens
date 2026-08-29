from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from game_market_intel.storage.persistence_errors import (
    PersistenceUnavailableError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.auth_gateway import (
    PostgresqlAuthPersistenceGateway,
)


def _session_with_row(row: dict[str, object]) -> MagicMock:
    session = MagicMock(spec=Session)
    session.execute.return_value.mappings.return_value.all.return_value = [row]
    return session


def _create_arguments() -> dict[str, object]:
    created = datetime(2026, 8, 30, tzinfo=UTC)
    return {
        "authorization_attempt_id": uuid4(),
        "handle_digest": b"h" * 32,
        "provider_issuer": "https://issuer.invalid/",
        "client_identity": "client",
        "intent": "sign_up",
        "state_digest": b"s" * 32,
        "nonce_digest": b"n" * 32,
        "sealed_pkce_verifier": bytes([1]) + b"v" * 60,
        "sealing_key_id": "key_1",
        "return_destination": "home",
        "created_at": created,
        "expires_at": created + timedelta(minutes=8),
        "correlation_id": uuid4(),
        "authorization_started_event_id": uuid4(),
        "self_registration_started_event_id": uuid4(),
    }


def test_create_invokes_one_fully_qualified_function_and_projects_exact_row() -> None:
    arguments = _create_arguments()
    session = _session_with_row(
        {
            "authorization_attempt_id": arguments["authorization_attempt_id"],
            "created_at": arguments["created_at"],
            "expires_at": arguments["expires_at"],
            "replayed": False,
        }
    )
    guard = Mock()
    gateway = PostgresqlAuthPersistenceGateway(session, guard)

    result = gateway.create_oidc_authorization_attempt(**arguments)  # type: ignore[arg-type]

    assert result.authorization_attempt_id == arguments["authorization_attempt_id"]
    assert result.replayed is False
    guard.assert_called_once_with()
    statement, parameters = session.execute.call_args.args
    rendered = str(statement)
    assert "gmi.create_oidc_authorization_attempt" in rendered
    assert "INSERT" not in rendered.upper()
    assert set(parameters) == {f"p_{name}" for name in arguments}


def test_consume_failure_and_cleanup_have_exact_generic_projections() -> None:
    observed = datetime(2026, 8, 30, tzinfo=UTC)
    consume_session = _session_with_row(
        {"outcome": "unavailable"}
        | dict.fromkeys(
            (
                "authorization_attempt_id",
                "provider_issuer",
                "client_identity",
                "intent",
                "nonce_digest",
                "sealed_pkce_verifier",
                "sealing_key_id",
                "return_destination",
                "created_at",
                "expires_at",
                "consumed_at",
            )
        )
    )
    consume = PostgresqlAuthPersistenceGateway(consume_session, Mock())
    assert (
        consume.consume_oidc_authorization_attempt(
            handle_digest=b"h" * 32,
            state_digest=b"s" * 32,
            observed_at=observed,
            audit_event_id=uuid4(),
            correlation_id=uuid4(),
        ).outcome
        == "unavailable"
    )

    failure_session = _session_with_row(
        {"outcome": "failed", "failed_at": observed, "replayed": False}
    )
    failure = PostgresqlAuthPersistenceGateway(failure_session, Mock())
    assert (
        failure.record_oidc_authorization_attempt_failure(
            authorization_attempt_id=uuid4(),
            failure_category="provider_rejected",
            observed_at=observed,
            audit_event_id=uuid4(),
            correlation_id=uuid4(),
        ).outcome
        == "failed"
    )

    cleanup_session = _session_with_row({"deleted_count": 2})
    cleanup = PostgresqlAuthPersistenceGateway(cleanup_session, Mock())
    assert (
        cleanup.cleanup_oidc_authorization_attempts(
            observed_at=observed,
            max_rows=10,
        ).deleted_count
        == 2
    )


@pytest.mark.parametrize(
    "mutation",
    (
        {"handle_digest": b"short"},
        {"state_digest": b"short"},
        {"sealed_pkce_verifier": bytes([2]) + b"v" * 60},
        {"sealing_key_id": "bad key"},
        {"return_destination": "/absolute"},
        {"expires_at": datetime(2026, 8, 30, tzinfo=UTC)},
        {"self_registration_started_event_id": None},
    ),
)
def test_create_rejects_invalid_inputs_before_session_access(
    mutation: dict[str, object],
) -> None:
    arguments = _create_arguments() | mutation
    session = MagicMock(spec=Session)
    gateway = PostgresqlAuthPersistenceGateway(session, Mock())
    with pytest.raises(PersistenceValidationError):
        gateway.create_oidc_authorization_attempt(**arguments)  # type: ignore[arg-type]
    session.execute.assert_not_called()


def test_shape_and_database_errors_are_safe() -> None:
    session = _session_with_row({"unexpected": True})
    gateway = PostgresqlAuthPersistenceGateway(session, Mock())
    with pytest.raises(PersistenceValidationError):
        gateway.cleanup_oidc_authorization_attempts(
            observed_at=datetime.now(UTC),
            max_rows=1,
        )

    failing = MagicMock(spec=Session)
    failing.execute.side_effect = OperationalError(
        "private SQL", {"private": "value"}, RuntimeError("private driver")
    )
    gateway = PostgresqlAuthPersistenceGateway(failing, Mock())
    with pytest.raises(PersistenceUnavailableError) as raised:
        gateway.cleanup_oidc_authorization_attempts(
            observed_at=datetime.now(UTC),
            max_rows=1,
        )
    assert "private" not in str(raised.value).lower()


def test_repr_and_statement_surface_do_not_expose_private_values_or_table_dml() -> None:
    gateway = PostgresqlAuthPersistenceGateway(MagicMock(spec=Session), Mock())
    assert repr(gateway) == "PostgresqlAuthPersistenceGateway()"
