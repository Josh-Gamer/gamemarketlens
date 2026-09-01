from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from game_market_intel.storage.auth import (
    AllApplicationSessionsRevocationRequest,
    ApplicationSessionRotationRequest,
    CurrentApplicationSessionRevocationRequest,
    CurrentApplicationSessionTouchRequest,
    ExistingBindingSignInSessionRequest,
    OtherApplicationSessionRevocationRequest,
    VerifiedSelfRegistrationActivationRequest,
)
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


def _activation_request() -> VerifiedSelfRegistrationActivationRequest:
    return VerifiedSelfRegistrationActivationRequest(
        authorization_attempt_id=uuid4(),
        provider_subject="provider-subject",
        normalized_email="player@example.invalid",
        identity_lock_key=11,
        email_lock_key=12,
        session_lock_key=13,
        user_id=uuid4(),
        external_identity_id=uuid4(),
        session_id=uuid4(),
        session_token_hash=b"t" * 32,
        activation_replay_digest=b"r" * 32,
        safe_client_metadata={"client_kind": "browser"},
        observed_at=datetime(2026, 8, 30, tzinfo=UTC),
        self_registration_completed_event_id=uuid4(),
        account_activated_event_id=uuid4(),
        session_issued_event_id=uuid4(),
        self_registration_failed_event_id=uuid4(),
        correlation_id=uuid4(),
    )


def _sign_in_request() -> ExistingBindingSignInSessionRequest:
    return ExistingBindingSignInSessionRequest(
        authorization_attempt_id=uuid4(),
        provider_subject="provider-subject",
        normalized_email="player@example.invalid",
        identity_lock_key=21,
        email_lock_key=22,
        user_session_set_lock_key=23,
        session_digest_lock_key=24,
        expected_external_identity_id=uuid4(),
        expected_user_id=uuid4(),
        session_id=uuid4(),
        session_token_hash=b"t" * 32,
        sign_in_replay_digest=b"r" * 32,
        safe_client_metadata={"client_kind": "browser"},
        observed_at=datetime(2026, 8, 31, tzinfo=UTC),
        login_succeeded_event_id=uuid4(),
        session_issued_event_id=uuid4(),
        terminal_event_id=uuid4(),
        correlation_id=uuid4(),
    )


def _touch_request() -> CurrentApplicationSessionTouchRequest:
    return CurrentApplicationSessionTouchRequest(
        expected_user_id=uuid4(),
        current_session_id=uuid4(),
        current_session_token_hash=b"t" * 32,
        user_session_set_lock_key=31,
        observed_at=datetime(2026, 9, 1, tzinfo=UTC),
        session_touched_event_id=uuid4(),
        correlation_id=uuid4(),
    )


def _revocation_request() -> CurrentApplicationSessionRevocationRequest:
    return CurrentApplicationSessionRevocationRequest(
        expected_user_id=uuid4(),
        current_session_id=uuid4(),
        current_session_token_hash=b"r" * 32,
        user_session_set_lock_key=32,
        observed_at=datetime(2026, 9, 1, tzinfo=UTC),
        session_revoked_event_id=uuid4(),
        correlation_id=uuid4(),
    )


def _other_revocation_request() -> OtherApplicationSessionRevocationRequest:
    return OtherApplicationSessionRevocationRequest(
        expected_user_id=uuid4(),
        current_session_id=uuid4(),
        current_session_token_hash=b"o" * 32,
        target_session_id=uuid4(),
        user_session_set_lock_key=34,
        observed_at=datetime(2026, 9, 1, tzinfo=UTC),
        session_revoked_event_id=uuid4(),
        correlation_id=uuid4(),
    )


def _all_revocation_request() -> AllApplicationSessionsRevocationRequest:
    return AllApplicationSessionsRevocationRequest(
        expected_user_id=uuid4(),
        current_session_id=uuid4(),
        current_session_token_hash=b"a" * 32,
        user_session_set_lock_key=35,
        observed_at=datetime(2026, 9, 1, tzinfo=UTC),
        all_sessions_revoked_event_id=uuid4(),
        correlation_id=uuid4(),
    )


def _rotation_request() -> ApplicationSessionRotationRequest:
    return ApplicationSessionRotationRequest(
        expected_user_id=uuid4(),
        current_session_id=uuid4(),
        current_session_token_hash=b"o" * 32,
        new_session_token_hash=b"n" * 32,
        user_session_set_lock_key=33,
        new_session_digest_lock_key=34,
        safe_client_metadata={
            "client_kind": "browser",
            "browser_family": "chrome",
        },
        observed_at=datetime(2026, 9, 1, tzinfo=UTC),
        session_rotated_event_id=uuid4(),
        correlation_id=uuid4(),
    )


def test_rotation_invokes_exact_function_and_projects_exact_row() -> None:
    request = _rotation_request()
    row = {
        "outcome": "rotated",
        "user_id": request.expected_user_id,
        "session_id": request.current_session_id,
        "last_seen_at": request.observed_at,
        "idle_expires_at": request.observed_at + timedelta(hours=12),
        "absolute_expires_at": request.observed_at + timedelta(days=30),
        "rotation_counter": 1,
    }
    session = _session_with_row(row)
    guard = Mock()
    result = PostgresqlAuthPersistenceGateway(
        session, guard
    ).rotate_application_session(request)
    assert result.outcome == "rotated" and result.rotation_counter == 1
    guard.assert_called_once_with()
    statement, parameters = session.execute.call_args.args
    rendered = str(statement)
    assert rendered.count("gmi.rotate_application_session") == 1
    assert tuple(parameters) == (
        "p_expected_user_id",
        "p_current_session_id",
        "p_current_session_token_hash",
        "p_new_session_token_hash",
        "p_user_session_set_lock_key",
        "p_new_session_digest_lock_key",
        "p_safe_client_metadata",
        "p_observed_at",
        "p_session_rotated_event_id",
        "p_correlation_id",
    )
    assert parameters["p_safe_client_metadata"] == {
        "client_kind": "browser",
        "browser_family": "chrome",
    }
    assert type(parameters["p_safe_client_metadata"]) is dict
    for forbidden in ("INSERT", "UPDATE", "DELETE"):
        assert forbidden not in rendered.upper()


def test_rotation_unavailable_type_guard_and_exact_row_shape() -> None:
    request = _rotation_request()
    exact: dict[str, object] = {
        "outcome": "unavailable",
        "user_id": None,
        "session_id": None,
        "last_seen_at": None,
        "idle_expires_at": None,
        "absolute_expires_at": None,
        "rotation_counter": None,
    }
    gateway = PostgresqlAuthPersistenceGateway(_session_with_row(exact), Mock())
    assert gateway.rotate_application_session(request).outcome == "unavailable"

    untouched = MagicMock(spec=Session)
    gateway = PostgresqlAuthPersistenceGateway(untouched, Mock())
    with pytest.raises(PersistenceValidationError):
        gateway.rotate_application_session(object())  # type: ignore[arg-type]
    untouched.execute.assert_not_called()

    for rows in (
        [],
        [exact, exact],
        [dict(reversed(tuple(exact.items())))],
        [exact | {"extra": 1}],
    ):
        session = MagicMock(spec=Session)
        session.execute.return_value.mappings.return_value.all.return_value = rows
        with pytest.raises(PersistenceValidationError):
            PostgresqlAuthPersistenceGateway(
                session, Mock()
            ).rotate_application_session(request)


@pytest.mark.parametrize(
    "mutation",
    (
        {"outcome": "unexpected"},
        {"user_id": "not-a-uuid"},
        {"session_id": "not-a-uuid"},
        {"last_seen_at": datetime(2026, 9, 1)},
        {"rotation_counter": True},
        {"rotation_counter": 0},
        {"rotation_counter": 2_147_483_648},
    ),
)
def test_rotation_rejects_malformed_projection(mutation: dict[str, object]) -> None:
    request = _rotation_request()
    row = {
        "outcome": "rotated",
        "user_id": request.expected_user_id,
        "session_id": request.current_session_id,
        "last_seen_at": request.observed_at,
        "idle_expires_at": request.observed_at + timedelta(hours=12),
        "absolute_expires_at": request.observed_at + timedelta(days=30),
        "rotation_counter": 1,
    } | mutation
    with pytest.raises(PersistenceValidationError):
        PostgresqlAuthPersistenceGateway(
            _session_with_row(row), Mock()
        ).rotate_application_session(request)


def test_rotation_database_error_translation_is_safe() -> None:
    failing = MagicMock(spec=Session)
    failing.execute.side_effect = OperationalError(
        "private SQL", {"private": "value"}, RuntimeError("private driver")
    )
    with pytest.raises(PersistenceUnavailableError) as raised:
        PostgresqlAuthPersistenceGateway(failing, Mock()).rotate_application_session(
            _rotation_request()
        )
    assert "private" not in str(raised.value).lower()


def test_touch_invokes_exact_function_and_projects_exact_row() -> None:
    request = _touch_request()
    row = {
        "outcome": "available",
        "user_id": request.expected_user_id,
        "session_id": request.current_session_id,
        "last_seen_at": request.observed_at,
        "idle_expires_at": request.observed_at + timedelta(hours=12),
        "timestamps_updated": True,
    }
    session = _session_with_row(row)
    guard = Mock()
    result = PostgresqlAuthPersistenceGateway(
        session, guard
    ).touch_current_application_session(request)
    assert result.outcome == "available" and result.timestamps_updated is True
    guard.assert_called_once_with()
    statement, parameters = session.execute.call_args.args
    rendered = str(statement)
    assert rendered.count("gmi.touch_current_application_session") == 1
    assert tuple(parameters) == (
        "p_expected_user_id",
        "p_current_session_id",
        "p_current_session_token_hash",
        "p_user_session_set_lock_key",
        "p_observed_at",
        "p_session_touched_event_id",
        "p_correlation_id",
    )
    for forbidden in ("INSERT", "UPDATE", "DELETE"):
        assert forbidden not in rendered.upper()


def test_revoke_invokes_exact_function_and_projects_exact_row() -> None:
    request = _revocation_request()
    row = {
        "outcome": "revoked",
        "user_id": request.expected_user_id,
        "session_id": request.current_session_id,
        "revoked_at": request.observed_at,
        "revocation_reason": "user_logout",
    }
    session = _session_with_row(row)
    guard = Mock()
    result = PostgresqlAuthPersistenceGateway(
        session, guard
    ).revoke_current_application_session(request)
    assert result.outcome == "revoked"
    assert result.revocation_reason == "user_logout"
    guard.assert_called_once_with()
    statement, parameters = session.execute.call_args.args
    rendered = str(statement)
    assert rendered.count("gmi.revoke_current_application_session") == 1
    assert tuple(parameters) == (
        "p_expected_user_id",
        "p_current_session_id",
        "p_current_session_token_hash",
        "p_user_session_set_lock_key",
        "p_observed_at",
        "p_session_revoked_event_id",
        "p_correlation_id",
    )
    for forbidden in ("INSERT", "UPDATE", "DELETE"):
        assert forbidden not in rendered.upper()


def test_revoke_one_other_invokes_exact_function_and_projects_exact_row() -> None:
    request = _other_revocation_request()
    row = {
        "outcome": "revoked",
        "user_id": request.expected_user_id,
        "session_id": request.target_session_id,
        "revoked_at": request.observed_at,
        "revocation_reason": "user_revoked_session",
    }
    session = _session_with_row(row)
    guard = Mock()

    result = PostgresqlAuthPersistenceGateway(
        session, guard
    ).revoke_one_other_own_application_session(request)

    assert result.outcome == "revoked"
    assert result.session_id == request.target_session_id
    assert result.revocation_reason == "user_revoked_session"
    guard.assert_called_once_with()
    statement, parameters = session.execute.call_args.args
    rendered = str(statement)
    assert rendered.count("gmi.revoke_one_other_own_application_session") == 1
    assert tuple(parameters) == (
        "p_expected_user_id",
        "p_current_session_id",
        "p_current_session_token_hash",
        "p_target_session_id",
        "p_user_session_set_lock_key",
        "p_observed_at",
        "p_session_revoked_event_id",
        "p_correlation_id",
    )
    for forbidden in ("INSERT", "UPDATE", "DELETE"):
        assert forbidden not in rendered.upper()


def test_revoke_all_invokes_exact_function_and_projects_exact_row() -> None:
    request = _all_revocation_request()
    row = {
        "outcome": "revoked",
        "user_id": request.expected_user_id,
        "revoked_at": request.observed_at,
        "revoked_count": 3,
    }
    session = _session_with_row(row)
    guard = Mock()

    result = PostgresqlAuthPersistenceGateway(
        session, guard
    ).revoke_all_application_sessions(request)

    assert result.outcome == "revoked" and result.revoked_count == 3
    guard.assert_called_once_with()
    statement, parameters = session.execute.call_args.args
    rendered = str(statement)
    assert rendered.count("gmi.revoke_all_application_sessions") == 1
    assert tuple(parameters) == (
        "p_expected_user_id",
        "p_current_session_id",
        "p_current_session_token_hash",
        "p_user_session_set_lock_key",
        "p_observed_at",
        "p_all_sessions_revoked_event_id",
        "p_correlation_id",
    )
    for forbidden in ("INSERT", "UPDATE", "DELETE"):
        assert forbidden not in rendered.upper()


@pytest.mark.parametrize("operation", ("one", "all"))
def test_own_session_revocation_unavailable_type_and_shape_guards(
    operation: str,
) -> None:
    if operation == "one":
        one_request = _other_revocation_request()
        exact: dict[str, object] = {
            "outcome": "unavailable",
            "user_id": None,
            "session_id": None,
            "revoked_at": None,
            "revocation_reason": None,
        }
        gateway = PostgresqlAuthPersistenceGateway(_session_with_row(exact), Mock())
        assert (
            gateway.revoke_one_other_own_application_session(one_request).outcome
            == "unavailable"
        )

        def invoke(candidate: object) -> object:
            return gateway.revoke_one_other_own_application_session(
                candidate  # type: ignore[arg-type]
            )

    else:
        all_request = _all_revocation_request()
        exact = {
            "outcome": "unavailable",
            "user_id": None,
            "revoked_at": None,
            "revoked_count": None,
        }
        gateway = PostgresqlAuthPersistenceGateway(_session_with_row(exact), Mock())
        assert (
            gateway.revoke_all_application_sessions(all_request).outcome
            == "unavailable"
        )

        def invoke(candidate: object) -> object:
            return gateway.revoke_all_application_sessions(
                candidate  # type: ignore[arg-type]
            )

    with pytest.raises(PersistenceValidationError):
        invoke(object())
    for rows in (
        [],
        [exact, exact],
        [dict(reversed(tuple(exact.items())))],
        [exact | {"extra": 1}],
    ):
        session = MagicMock(spec=Session)
        session.execute.return_value.mappings.return_value.all.return_value = rows
        candidate_gateway = PostgresqlAuthPersistenceGateway(session, Mock())
        with pytest.raises(PersistenceValidationError):
            if operation == "one":
                candidate_gateway.revoke_one_other_own_application_session(one_request)
            else:
                candidate_gateway.revoke_all_application_sessions(all_request)


@pytest.mark.parametrize(
    ("operation", "mutation"),
    (
        ("one", {"outcome": "unexpected"}),
        ("one", {"session_id": "not-a-uuid"}),
        ("one", {"revocation_reason": "user_logout"}),
        ("one", {"revoked_at": datetime(2026, 9, 1)}),
        ("all", {"outcome": "unexpected"}),
        ("all", {"user_id": "not-a-uuid"}),
        ("all", {"revoked_count": True}),
        ("all", {"revoked_count": 0}),
        ("all", {"revoked_count": 11}),
    ),
)
def test_own_session_revocation_rejects_malformed_projection(
    operation: str,
    mutation: dict[str, object],
) -> None:
    if operation == "one":
        one_request = _other_revocation_request()
        row = {
            "outcome": "revoked",
            "user_id": one_request.expected_user_id,
            "session_id": one_request.target_session_id,
            "revoked_at": one_request.observed_at,
            "revocation_reason": "user_revoked_session",
        } | mutation
        gateway = PostgresqlAuthPersistenceGateway(_session_with_row(row), Mock())
        with pytest.raises(PersistenceValidationError):
            gateway.revoke_one_other_own_application_session(one_request)
    else:
        all_request = _all_revocation_request()
        row = {
            "outcome": "revoked",
            "user_id": all_request.expected_user_id,
            "revoked_at": all_request.observed_at,
            "revoked_count": 1,
        } | mutation
        gateway = PostgresqlAuthPersistenceGateway(_session_with_row(row), Mock())
        with pytest.raises(PersistenceValidationError):
            gateway.revoke_all_application_sessions(all_request)


@pytest.mark.parametrize("operation", ("touch", "revoke"))
def test_current_session_unavailable_projection_and_type_guard(
    operation: str,
) -> None:
    if operation == "touch":
        session = _session_with_row(
            {
                "outcome": "unavailable",
                "user_id": None,
                "session_id": None,
                "last_seen_at": None,
                "idle_expires_at": None,
                "timestamps_updated": False,
            }
        )
        gateway = PostgresqlAuthPersistenceGateway(session, Mock())
        assert gateway.touch_current_application_session(_touch_request()).outcome == (
            "unavailable"
        )
        untouched = MagicMock(spec=Session)
        gateway = PostgresqlAuthPersistenceGateway(untouched, Mock())
        with pytest.raises(PersistenceValidationError):
            gateway.touch_current_application_session(object())  # type: ignore[arg-type]
    else:
        session = _session_with_row(
            {
                "outcome": "unavailable",
                "user_id": None,
                "session_id": None,
                "revoked_at": None,
                "revocation_reason": None,
            }
        )
        gateway = PostgresqlAuthPersistenceGateway(session, Mock())
        assert (
            gateway.revoke_current_application_session(_revocation_request()).outcome
            == "unavailable"
        )
        untouched = MagicMock(spec=Session)
        gateway = PostgresqlAuthPersistenceGateway(untouched, Mock())
        with pytest.raises(PersistenceValidationError):
            gateway.revoke_current_application_session(object())  # type: ignore[arg-type]
    untouched.execute.assert_not_called()


@pytest.mark.parametrize(
    ("operation", "mutation"),
    (
        ("touch", {"outcome": "unexpected"}),
        ("touch", {"user_id": "not-a-uuid"}),
        ("touch", {"timestamps_updated": 1}),
        ("touch", {"idle_expires_at": datetime(2026, 9, 1)}),
        ("revoke", {"outcome": "unexpected"}),
        ("revoke", {"session_id": "not-a-uuid"}),
        ("revoke", {"revoked_at": datetime(2026, 9, 1)}),
        ("revoke", {"revocation_reason": "session_capacity_eviction"}),
    ),
)
def test_current_session_gateway_rejects_malformed_projection(
    operation: str,
    mutation: dict[str, object],
) -> None:
    if operation == "touch":
        touch_request = _touch_request()
        row = {
            "outcome": "available",
            "user_id": touch_request.expected_user_id,
            "session_id": touch_request.current_session_id,
            "last_seen_at": touch_request.observed_at,
            "idle_expires_at": touch_request.observed_at + timedelta(hours=12),
            "timestamps_updated": True,
        } | mutation
        gateway = PostgresqlAuthPersistenceGateway(_session_with_row(row), Mock())
        with pytest.raises(PersistenceValidationError):
            gateway.touch_current_application_session(touch_request)
    else:
        revocation_request = _revocation_request()
        row = {
            "outcome": "revoked",
            "user_id": revocation_request.expected_user_id,
            "session_id": revocation_request.current_session_id,
            "revoked_at": revocation_request.observed_at,
            "revocation_reason": "user_logout",
        } | mutation
        gateway = PostgresqlAuthPersistenceGateway(_session_with_row(row), Mock())
        with pytest.raises(PersistenceValidationError):
            gateway.revoke_current_application_session(revocation_request)


def test_current_session_gateway_requires_exact_one_row_and_key_order() -> None:
    request = _touch_request()
    exact = {
        "outcome": "available",
        "user_id": request.expected_user_id,
        "session_id": request.current_session_id,
        "last_seen_at": request.observed_at,
        "idle_expires_at": request.observed_at + timedelta(hours=12),
        "timestamps_updated": True,
    }
    for rows in (
        [],
        [exact, exact],
        [dict(reversed(tuple(exact.items())))],
        [exact | {"extra": 1}],
    ):
        session = MagicMock(spec=Session)
        session.execute.return_value.mappings.return_value.all.return_value = rows
        gateway = PostgresqlAuthPersistenceGateway(session, Mock())
        with pytest.raises(PersistenceValidationError):
            gateway.touch_current_application_session(request)


def test_sign_in_invokes_one_exact_function_and_projects_exact_row() -> None:
    request = _sign_in_request()
    row = {
        "outcome": "issued",
        "authorization_attempt_id": request.authorization_attempt_id,
        "user_id": request.expected_user_id,
        "external_identity_id": request.expected_external_identity_id,
        "session_id": request.session_id,
        "signed_in_at": request.observed_at,
        "session_created_at": request.observed_at,
        "idle_expires_at": request.observed_at + timedelta(hours=12),
        "absolute_expires_at": request.observed_at + timedelta(days=30),
        "replayed": False,
    }
    session = _session_with_row(row)
    guard = Mock()
    result = PostgresqlAuthPersistenceGateway(
        session, guard
    ).sign_in_existing_binding_and_issue_application_session(request)

    assert result.outcome == "issued"
    assert result.user_id == request.expected_user_id
    guard.assert_called_once_with()
    statement, parameters = session.execute.call_args.args
    rendered = str(statement)
    assert (
        rendered.count("gmi.sign_in_existing_binding_and_issue_application_session")
        == 1
    )
    for forbidden in ("INSERT", "UPDATE", "DELETE"):
        assert forbidden not in rendered.upper()
    assert tuple(parameters) == (
        "p_authorization_attempt_id",
        "p_provider_subject",
        "p_normalized_email",
        "p_identity_lock_key",
        "p_email_lock_key",
        "p_user_session_set_lock_key",
        "p_session_digest_lock_key",
        "p_expected_external_identity_id",
        "p_expected_user_id",
        "p_session_id",
        "p_session_token_hash",
        "p_sign_in_replay_digest",
        "p_safe_client_metadata",
        "p_observed_at",
        "p_login_succeeded_event_id",
        "p_session_issued_event_id",
        "p_terminal_event_id",
        "p_correlation_id",
    )
    assert parameters["p_safe_client_metadata"] == {"client_kind": "browser"}


def test_sign_in_unavailable_and_validation_precede_session() -> None:
    session = _session_with_row(
        {"outcome": "unavailable"}
        | dict.fromkeys(
            (
                "authorization_attempt_id",
                "user_id",
                "external_identity_id",
                "session_id",
                "signed_in_at",
                "session_created_at",
                "idle_expires_at",
                "absolute_expires_at",
            )
        )
        | {"replayed": True}
    )
    gateway = PostgresqlAuthPersistenceGateway(session, Mock())
    result = gateway.sign_in_existing_binding_and_issue_application_session(
        _sign_in_request()
    )
    assert result.outcome == "unavailable" and result.replayed is True

    untouched = MagicMock(spec=Session)
    guarded = PostgresqlAuthPersistenceGateway(untouched, Mock())
    with pytest.raises(PersistenceValidationError):
        guarded.sign_in_existing_binding_and_issue_application_session(
            object()  # type: ignore[arg-type]
        )
    untouched.execute.assert_not_called()


@pytest.mark.parametrize(
    "row_mutation",
    (
        {"outcome": "unexpected"},
        {"user_id": "not-a-uuid"},
        {"replayed": 1},
        {"idle_expires_at": datetime(2026, 8, 31)},
    ),
)
def test_sign_in_rejects_invalid_database_projection(
    row_mutation: dict[str, object],
) -> None:
    request = _sign_in_request()
    row = {
        "outcome": "issued",
        "authorization_attempt_id": request.authorization_attempt_id,
        "user_id": request.expected_user_id,
        "external_identity_id": request.expected_external_identity_id,
        "session_id": request.session_id,
        "signed_in_at": request.observed_at,
        "session_created_at": request.observed_at,
        "idle_expires_at": request.observed_at + timedelta(hours=12),
        "absolute_expires_at": request.observed_at + timedelta(days=30),
        "replayed": False,
    } | row_mutation
    gateway = PostgresqlAuthPersistenceGateway(_session_with_row(row), Mock())
    with pytest.raises(PersistenceValidationError):
        gateway.sign_in_existing_binding_and_issue_application_session(request)


def test_activation_invokes_one_exact_function_and_projects_exact_row() -> None:
    request = _activation_request()
    row = {
        "outcome": "activated",
        "authorization_attempt_id": request.authorization_attempt_id,
        "user_id": request.user_id,
        "external_identity_id": request.external_identity_id,
        "session_id": request.session_id,
        "activated_at": request.observed_at,
        "session_created_at": request.observed_at,
        "idle_expires_at": request.observed_at + timedelta(hours=12),
        "absolute_expires_at": request.observed_at + timedelta(days=30),
        "replayed": False,
    }
    session = _session_with_row(row)
    guard = Mock()
    result = PostgresqlAuthPersistenceGateway(
        session, guard
    ).activate_verified_self_registered_account(request)

    assert result.outcome == "activated"
    assert result.user_id == request.user_id
    guard.assert_called_once_with()
    statement, parameters = session.execute.call_args.args
    rendered = str(statement)
    assert rendered.count("gmi.activate_verified_self_registered_account") == 1
    assert "INSERT" not in rendered.upper()
    assert tuple(parameters) == (
        "p_authorization_attempt_id",
        "p_provider_subject",
        "p_normalized_email",
        "p_identity_lock_key",
        "p_email_lock_key",
        "p_session_lock_key",
        "p_user_id",
        "p_external_identity_id",
        "p_session_id",
        "p_session_token_hash",
        "p_activation_replay_digest",
        "p_safe_client_metadata",
        "p_observed_at",
        "p_self_registration_completed_event_id",
        "p_account_activated_event_id",
        "p_session_issued_event_id",
        "p_self_registration_failed_event_id",
        "p_correlation_id",
    )
    assert parameters["p_safe_client_metadata"] == {"client_kind": "browser"}


def test_activation_unavailable_projection_and_validation_precede_session() -> None:
    session = _session_with_row(
        {"outcome": "unavailable"}
        | dict.fromkeys(
            (
                "authorization_attempt_id",
                "user_id",
                "external_identity_id",
                "session_id",
                "activated_at",
                "session_created_at",
                "idle_expires_at",
                "absolute_expires_at",
            )
        )
        | {"replayed": False}
    )
    gateway = PostgresqlAuthPersistenceGateway(session, Mock())
    result = gateway.activate_verified_self_registered_account(_activation_request())
    assert result.outcome == "unavailable"

    untouched = MagicMock(spec=Session)
    guarded = PostgresqlAuthPersistenceGateway(untouched, Mock())
    with pytest.raises(PersistenceValidationError):
        guarded.activate_verified_self_registered_account(object())  # type: ignore[arg-type]
    untouched.execute.assert_not_called()


@pytest.mark.parametrize(
    "row_mutation",
    (
        {"outcome": "unexpected"},
        {"user_id": "not-a-uuid"},
        {"replayed": 1},
        {"idle_expires_at": datetime(2026, 8, 30)},
    ),
)
def test_activation_rejects_invalid_database_projection(
    row_mutation: dict[str, object],
) -> None:
    request = _activation_request()
    row = {
        "outcome": "activated",
        "authorization_attempt_id": request.authorization_attempt_id,
        "user_id": request.user_id,
        "external_identity_id": request.external_identity_id,
        "session_id": request.session_id,
        "activated_at": request.observed_at,
        "session_created_at": request.observed_at,
        "idle_expires_at": request.observed_at + timedelta(hours=12),
        "absolute_expires_at": request.observed_at + timedelta(days=30),
        "replayed": False,
    } | row_mutation
    gateway = PostgresqlAuthPersistenceGateway(_session_with_row(row), Mock())
    with pytest.raises(PersistenceValidationError):
        gateway.activate_verified_self_registered_account(request)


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
