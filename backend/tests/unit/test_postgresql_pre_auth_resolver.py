from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from typing import Any, cast
from unittest.mock import MagicMock, Mock, create_autospec
from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from game_market_intel.storage.persistence_errors import (
    PersistenceUnavailableError,
    PersistenceUnitOfWorkStateError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.pre_auth_resolver import (
    PostgresqlPreAuthResolver,
)
from game_market_intel.storage.pre_auth import (
    PreAuthApplicationSessionProjection,
    PreAuthExternalIdentityProjection,
    PreAuthInvitationProjection,
    PreAuthResolver,
)


def _as_protocol(resolver: PreAuthResolver) -> PreAuthResolver:
    return resolver


def _dependencies() -> tuple[MagicMock, Mock, PostgresqlPreAuthResolver]:
    session = create_autospec(Session, instance=True)
    guard = Mock()
    return session, guard, PostgresqlPreAuthResolver(session, guard)


def _rows(session: MagicMock, *rows: dict[str, Any]) -> None:
    session.execute.return_value.mappings.return_value.all.return_value = list(rows)


def _identity_row(**overrides: object) -> dict[str, object]:
    now = datetime(2026, 8, 29, 12, 0, tzinfo=timezone(timedelta(hours=8)))
    row: dict[str, object] = {
        "external_identity_id": uuid4(),
        "user_id": uuid4(),
        "user_role": "user",
        "user_status": "active",
        "user_updated_at": now,
        "user_deleted_at": None,
    }
    row.update(overrides)
    return row


def _invitation_row(**overrides: object) -> dict[str, object]:
    now = datetime(2026, 8, 29, 4, 0, tzinfo=UTC)
    row: dict[str, object] = {
        "invitation_id": uuid4(),
        "invited_email": "private@example.invalid",
        "created_at": now,
        "expires_at": now + timedelta(hours=1),
        "consumed_at": None,
        "consumed_by_user_id": None,
        "revoked_at": None,
    }
    row.update(overrides)
    return row


def _session_row(**overrides: object) -> dict[str, object]:
    now = datetime(2026, 8, 29, 4, 0, tzinfo=UTC)
    row: dict[str, object] = {
        "session_id": uuid4(),
        "user_id": uuid4(),
        "created_at": now,
        "last_seen_at": now,
        "idle_expires_at": now + timedelta(minutes=30),
        "absolute_expires_at": now + timedelta(hours=8),
        "revoked_at": None,
        "user_role": "user",
        "user_status": "active",
        "user_updated_at": now,
        "user_deleted_at": None,
    }
    row.update(overrides)
    return row


def test_implementation_satisfies_protocol_and_repr_is_bounded() -> None:
    session, _guard, resolver = _dependencies()

    assert _as_protocol(resolver) is resolver
    rendered = repr(resolver).lower()
    assert "session" not in rendered
    assert "select" not in rendered
    assert repr(session) not in rendered


@pytest.mark.parametrize(
    ("method_name", "arguments"),
    (
        ("resolve_external_identity", ("issuer", "subject")),
        ("resolve_invitation", (b"i" * 32,)),
        ("resolve_application_session", (b"s" * 32,)),
    ),
)
def test_active_guard_runs_before_validation_or_session_access(
    method_name: str,
    arguments: tuple[object, ...],
) -> None:
    session, guard, resolver = _dependencies()
    guard.side_effect = PersistenceUnitOfWorkStateError()

    with pytest.raises(PersistenceUnitOfWorkStateError):
        getattr(resolver, method_name)(*arguments)

    guard.assert_called_once_with()
    session.execute.assert_not_called()


def test_external_identity_uses_one_exact_bound_function_statement() -> None:
    session, guard, resolver = _dependencies()
    row = _identity_row()
    _rows(session, row)

    issuer = "https://identity.example.invalid/tenant"
    subject = " private-subject-value "
    result = resolver.resolve_external_identity(issuer, subject)

    assert isinstance(result, PreAuthExternalIdentityProjection)
    assert result.external_identity_id == row["external_identity_id"]
    assert result.user_id == row["user_id"]
    assert result.user_updated_at.tzinfo is UTC
    guard.assert_called_once_with()
    session.execute.assert_called_once()
    statement, parameters = session.execute.call_args.args
    rendered = str(statement)
    assert "gmi.preauth_resolve_external_identity(:p_issuer, :p_subject)" in rendered
    assert "gmi.external_identities" not in rendered
    assert "gmi.users" not in rendered
    assert parameters == {"p_issuer": issuer, "p_subject": subject}
    assert issuer not in rendered
    assert subject not in rendered


def test_invitation_uses_copied_digest_and_returns_lifecycle_data() -> None:
    session, _guard, resolver = _dependencies()
    now = datetime(2026, 8, 29, 4, 0, tzinfo=UTC)
    row = _invitation_row(
        consumed_at=now + timedelta(minutes=2),
        consumed_by_user_id=uuid4(),
    )
    _rows(session, row)
    digest = b"i" * 32

    result = resolver.resolve_invitation(digest)

    assert isinstance(result, PreAuthInvitationProjection)
    assert result.consumed_at == row["consumed_at"]
    statement, parameters = session.execute.call_args.args
    assert "gmi.preauth_resolve_invitation(:p_token_hash)" in str(statement)
    assert parameters["p_token_hash"] == digest
    assert parameters["p_token_hash"] is not digest
    assert digest.hex() not in str(statement)


def test_application_session_returns_disabled_revoked_projection_without_decision() -> (
    None
):
    session, _guard, resolver = _dependencies()
    now = datetime(2026, 8, 29, 4, 0, tzinfo=UTC)
    row = _session_row(user_status="disabled", revoked_at=now)
    _rows(session, row)

    result = resolver.resolve_application_session(b"s" * 32)

    assert isinstance(result, PreAuthApplicationSessionProjection)
    assert result.user_status == "disabled"
    assert result.revoked_at == now
    statement, parameters = session.execute.call_args.args
    assert "gmi.preauth_resolve_application_session(:p_session_token_hash)" in str(
        statement
    )
    assert parameters["p_session_token_hash"] == b"s" * 32
    assert not hasattr(result, "accepted")
    assert not hasattr(result, "authenticated")


@pytest.mark.parametrize(
    ("method_name", "arguments"),
    (
        ("resolve_external_identity", ("issuer", "subject")),
        ("resolve_invitation", (b"i" * 32,)),
        ("resolve_application_session", (b"s" * 32,)),
    ),
)
def test_zero_rows_returns_none(
    method_name: str,
    arguments: tuple[object, ...],
) -> None:
    session, _guard, resolver = _dependencies()
    _rows(session)

    assert getattr(resolver, method_name)(*arguments) is None
    session.execute.assert_called_once()


def test_multiple_rows_or_non_exact_shape_fails_closed() -> None:
    session, _guard, resolver = _dependencies()
    row = _identity_row()
    _rows(session, row, row)
    with pytest.raises(PersistenceValidationError):
        resolver.resolve_external_identity("issuer", "subject")

    session.reset_mock()
    malformed = _identity_row()
    malformed["unexpected"] = "private-value"
    _rows(session, malformed)
    with pytest.raises(PersistenceValidationError) as raised:
        resolver.resolve_external_identity("issuer", "subject")
    assert "private-value" not in str(raised.value)


@pytest.mark.parametrize(
    "issuer",
    (
        "",
        " leading",
        "trailing ",
        "x" * 2049,
        "nul\x00value",
        7,
        None,
    ),
)
def test_issuer_validation_precedes_session_access(issuer: object) -> None:
    session, guard, resolver = _dependencies()

    with pytest.raises(PersistenceValidationError):
        resolver.resolve_external_identity(cast(str, issuer), "subject")

    guard.assert_called_once_with()
    session.execute.assert_not_called()


@pytest.mark.parametrize(
    "subject",
    ("", "x" * 513, "nul\x00value", 7, None),
)
def test_subject_validation_precedes_session_access(subject: object) -> None:
    session, _guard, resolver = _dependencies()

    with pytest.raises(PersistenceValidationError):
        resolver.resolve_external_identity("issuer", cast(str, subject))

    session.execute.assert_not_called()


@pytest.mark.parametrize(
    "digest",
    (b"", b"x" * 31, b"x" * 33, bytearray(b"x" * 32), "x" * 32, None),
)
@pytest.mark.parametrize(
    "method_name",
    ("resolve_invitation", "resolve_application_session"),
)
def test_digest_validation_precedes_session_access(
    method_name: str,
    digest: object,
) -> None:
    session, _guard, resolver = _dependencies()

    with pytest.raises(PersistenceValidationError):
        getattr(resolver, method_name)(digest)

    session.execute.assert_not_called()


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("external_identity_id", "not-uuid"),
        ("user_id", "not-uuid"),
        ("user_role", "root"),
        ("user_status", "unknown"),
        ("user_updated_at", "not-datetime"),
        ("user_deleted_at", "not-datetime"),
    ),
)
def test_identity_output_types_and_closed_role_status_are_validated(
    field: str,
    value: object,
) -> None:
    session, _guard, resolver = _dependencies()
    _rows(session, _identity_row(**{field: value}))

    with pytest.raises(PersistenceValidationError):
        resolver.resolve_external_identity("issuer", "subject")


def test_naive_timestamp_fails_closed_without_value_disclosure() -> None:
    session, _guard, resolver = _dependencies()
    _rows(session, _invitation_row(created_at=datetime(2026, 8, 29, 4, 0)))

    with pytest.raises(PersistenceValidationError) as raised:
        resolver.resolve_invitation(b"i" * 32)

    assert "2026" not in str(raised.value)


def test_sqlalchemy_failure_uses_safe_translation() -> None:
    session, _guard, resolver = _dependencies()
    session.execute.side_effect = OperationalError(
        "private SQL marker",
        {"private": "parameter marker"},
        RuntimeError("private driver marker"),
    )

    with pytest.raises(PersistenceUnavailableError) as raised:
        resolver.resolve_external_identity("private-issuer", "private-subject")

    rendered = str(raised.value).lower()
    assert "private" not in rendered
    assert raised.value.__cause__ is None
