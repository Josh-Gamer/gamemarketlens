from __future__ import annotations

from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

import pytest

import game_market_intel.storage.auth as auth
from game_market_intel.storage.auth import (
    AuthPersistenceGateway,
    AuthPersistenceUnitOfWork,
    ExistingBindingSignInSessionRequest,
    ExistingBindingSignInSessionResult,
    OidcAuthorizationAttemptCleanupResult,
    OidcAuthorizationAttemptConsumeResult,
    OidcAuthorizationAttemptCreateResult,
    OidcAuthorizationAttemptFailureResult,
    VerifiedSelfRegistrationActivationRequest,
    VerifiedSelfRegistrationActivationResult,
)


def _public_members(protocol: type[object]) -> set[str]:
    return {name for name in vars(protocol) if not name.startswith("_")}


def test_protocol_surfaces_are_exact_and_function_only() -> None:
    assert _public_members(AuthPersistenceGateway) == {
        "activate_verified_self_registered_account",
        "create_oidc_authorization_attempt",
        "consume_oidc_authorization_attempt",
        "record_oidc_authorization_attempt_failure",
        "cleanup_oidc_authorization_attempts",
        "sign_in_existing_binding_and_issue_application_session",
    }
    assert _public_members(AuthPersistenceUnitOfWork) == {
        "gateway",
        "commit",
        "rollback",
    }
    forbidden = {"engine", "execute", "session", "users", "accounts", "provider"}
    assert forbidden.isdisjoint(vars(AuthPersistenceUnitOfWork))


def _activation_request(
    **overrides: object,
) -> VerifiedSelfRegistrationActivationRequest:
    observed = datetime(2026, 8, 30, 12, 0, tzinfo=UTC)
    values: dict[str, object] = {
        "authorization_attempt_id": uuid4(),
        "provider_subject": "provider-subject",
        "normalized_email": "Player@example.invalid",
        "identity_lock_key": -(2**63),
        "email_lock_key": 0,
        "session_lock_key": 2**63 - 1,
        "user_id": uuid4(),
        "external_identity_id": uuid4(),
        "session_id": uuid4(),
        "session_token_hash": b"t" * 32,
        "activation_replay_digest": b"r" * 32,
        "safe_client_metadata": {
            "client_kind": "browser",
            "browser_family": "chrome",
            "operating_system_family": "windows",
        },
        "observed_at": observed,
        "self_registration_completed_event_id": uuid4(),
        "account_activated_event_id": uuid4(),
        "session_issued_event_id": uuid4(),
        "self_registration_failed_event_id": uuid4(),
        "correlation_id": uuid4(),
    }
    values.update(overrides)
    return VerifiedSelfRegistrationActivationRequest(**values)  # type: ignore[arg-type]


def _sign_in_request(**overrides: object) -> ExistingBindingSignInSessionRequest:
    values: dict[str, object] = {
        "authorization_attempt_id": uuid4(),
        "provider_subject": "provider-subject",
        "normalized_email": "player@example.invalid",
        "identity_lock_key": -(2**63),
        "email_lock_key": -1,
        "user_session_set_lock_key": 1,
        "session_digest_lock_key": 2**63 - 1,
        "expected_external_identity_id": uuid4(),
        "expected_user_id": uuid4(),
        "session_id": uuid4(),
        "session_token_hash": b"t" * 32,
        "sign_in_replay_digest": b"r" * 32,
        "safe_client_metadata": {"client_kind": "browser"},
        "observed_at": datetime(2026, 8, 31, 12, 0, tzinfo=UTC),
        "login_succeeded_event_id": uuid4(),
        "session_issued_event_id": uuid4(),
        "login_failed_event_id": uuid4(),
        "correlation_id": uuid4(),
    }
    values.update(overrides)
    return ExistingBindingSignInSessionRequest(**values)  # type: ignore[arg-type]


def test_sign_in_records_are_exact_frozen_slotted_utc_and_defensive() -> None:
    assert tuple(
        field_.name for field_ in fields(ExistingBindingSignInSessionRequest)
    ) == (
        "authorization_attempt_id",
        "provider_subject",
        "normalized_email",
        "identity_lock_key",
        "email_lock_key",
        "user_session_set_lock_key",
        "session_digest_lock_key",
        "expected_external_identity_id",
        "expected_user_id",
        "session_id",
        "session_token_hash",
        "sign_in_replay_digest",
        "safe_client_metadata",
        "observed_at",
        "login_succeeded_event_id",
        "session_issued_event_id",
        "login_failed_event_id",
        "correlation_id",
    )
    assert tuple(
        field_.name for field_ in fields(ExistingBindingSignInSessionResult)
    ) == (
        "outcome",
        "authorization_attempt_id",
        "user_id",
        "external_identity_id",
        "session_id",
        "signed_in_at",
        "session_created_at",
        "idle_expires_at",
        "absolute_expires_at",
        "replayed",
    )
    metadata = {"client_kind": "browser", "browser_family": "chrome"}
    request = _sign_in_request(
        safe_client_metadata=metadata,
        observed_at=datetime(2026, 8, 31, 20, 0, tzinfo=timezone(timedelta(hours=8))),
    )
    metadata["browser_family"] = "firefox"
    assert dict(request.safe_client_metadata)["browser_family"] == "chrome"
    assert request.observed_at.tzinfo is UTC
    assert not hasattr(request, "__dict__")
    with pytest.raises(FrozenInstanceError):
        request.provider_subject = "changed"  # type: ignore[misc]
    rendered = repr(request)
    for value in (
        request.provider_subject,
        request.normalized_email,
        str(request.authorization_attempt_id),
        str(request.expected_user_id),
        str(request.identity_lock_key),
    ):
        assert value not in rendered

    result = ExistingBindingSignInSessionResult(
        outcome="issued",
        authorization_attempt_id=request.authorization_attempt_id,
        user_id=request.expected_user_id,
        external_identity_id=request.expected_external_identity_id,
        session_id=request.session_id,
        signed_in_at=request.observed_at,
        session_created_at=request.observed_at,
        idle_expires_at=request.observed_at + timedelta(hours=12),
        absolute_expires_at=request.observed_at + timedelta(days=30),
        replayed=False,
    )
    assert result.signed_in_at is not None and result.signed_in_at.tzinfo is UTC


@pytest.mark.parametrize(
    ("field_name", "invalid"),
    (
        ("provider_subject", " subject"),
        ("normalized_email", "player@Example.invalid"),
        ("user_session_set_lock_key", 2**63),
        ("session_digest_lock_key", True),
        ("session_token_hash", b"short"),
        ("sign_in_replay_digest", bytearray(b"r" * 32)),
        ("observed_at", datetime(2026, 8, 31)),
        ("safe_client_metadata", {"client_kind": "native"}),
        ("safe_client_metadata", {"client_kind": "browser", "extra": "value"}),
    ),
)
def test_sign_in_request_rejects_noncanonical_or_unbounded_inputs(
    field_name: str,
    invalid: object,
) -> None:
    with pytest.raises(ValueError):
        _sign_in_request(**{field_name: invalid})


def test_sign_in_unavailable_result_is_generic() -> None:
    result = ExistingBindingSignInSessionResult(
        outcome="unavailable",
        authorization_attempt_id=None,
        user_id=None,
        external_identity_id=None,
        session_id=None,
        signed_in_at=None,
        session_created_at=None,
        idle_expires_at=None,
        absolute_expires_at=None,
        replayed=True,
    )
    assert result.replayed is True
    with pytest.raises(ValueError, match="empty"):
        ExistingBindingSignInSessionResult(
            outcome="unavailable",
            authorization_attempt_id=uuid4(),
            user_id=None,
            external_identity_id=None,
            session_id=None,
            signed_in_at=None,
            session_created_at=None,
            idle_expires_at=None,
            absolute_expires_at=None,
            replayed=False,
        )


def test_activation_records_are_exact_frozen_slotted_utc_and_defensive() -> None:
    assert tuple(
        field_.name for field_ in fields(VerifiedSelfRegistrationActivationRequest)
    ) == (
        "authorization_attempt_id",
        "provider_subject",
        "normalized_email",
        "identity_lock_key",
        "email_lock_key",
        "session_lock_key",
        "user_id",
        "external_identity_id",
        "session_id",
        "session_token_hash",
        "activation_replay_digest",
        "safe_client_metadata",
        "observed_at",
        "self_registration_completed_event_id",
        "account_activated_event_id",
        "session_issued_event_id",
        "self_registration_failed_event_id",
        "correlation_id",
    )
    assert tuple(
        field_.name for field_ in fields(VerifiedSelfRegistrationActivationResult)
    ) == (
        "outcome",
        "authorization_attempt_id",
        "user_id",
        "external_identity_id",
        "session_id",
        "activated_at",
        "session_created_at",
        "idle_expires_at",
        "absolute_expires_at",
        "replayed",
    )
    metadata = {"client_kind": "browser", "browser_family": "chrome"}
    token = bytes(bytearray(b"t" * 32))
    replay = bytes(bytearray(b"r" * 32))
    request = _activation_request(
        safe_client_metadata=metadata,
        session_token_hash=token,
        activation_replay_digest=replay,
        observed_at=datetime(2026, 8, 30, 20, 0, tzinfo=timezone(timedelta(hours=8))),
    )
    metadata["browser_family"] = "firefox"
    assert dict(request.safe_client_metadata) == {
        "client_kind": "browser",
        "browser_family": "chrome",
    }
    with pytest.raises(TypeError):
        request.safe_client_metadata["client_kind"] = "other"  # type: ignore[index]
    assert (
        request.session_token_hash == token and request.session_token_hash is not token
    )
    assert request.activation_replay_digest == replay
    assert request.observed_at.tzinfo is UTC
    assert not hasattr(request, "__dict__")
    with pytest.raises(FrozenInstanceError):
        request.provider_subject = "changed"  # type: ignore[misc]

    activated_at = datetime(2026, 8, 30, 20, 0, tzinfo=timezone(timedelta(hours=8)))
    result = VerifiedSelfRegistrationActivationResult(
        outcome="activated",
        authorization_attempt_id=request.authorization_attempt_id,
        user_id=request.user_id,
        external_identity_id=request.external_identity_id,
        session_id=request.session_id,
        activated_at=activated_at,
        session_created_at=activated_at,
        idle_expires_at=activated_at + timedelta(hours=12),
        absolute_expires_at=activated_at + timedelta(days=30),
        replayed=False,
    )
    assert result.activated_at is not None and result.activated_at.tzinfo is UTC
    assert not hasattr(result, "__dict__")


@pytest.mark.parametrize(
    ("field_name", "invalid"),
    (
        ("provider_subject", " subject"),
        ("provider_subject", "subject\x00"),
        ("normalized_email", "local@Example.invalid"),
        ("normalized_email", "local@.example.invalid"),
        ("normalized_email", "local@example..invalid"),
        ("identity_lock_key", True),
        ("email_lock_key", 2**63),
        ("session_token_hash", b"short"),
        ("activation_replay_digest", bytearray(b"r" * 32)),
        ("observed_at", datetime(2026, 8, 30)),
        ("safe_client_metadata", {"client_kind": "native"}),
        ("safe_client_metadata", {"client_kind": "browser", "extra": "value"}),
        ("safe_client_metadata", {"client_kind": "browser", "browser_family": True}),
        ("safe_client_metadata", {"client_kind": "browser", "browser_family": {}}),
    ),
)
def test_activation_request_rejects_noncanonical_or_unbounded_inputs(
    field_name: str,
    invalid: object,
) -> None:
    with pytest.raises(ValueError):
        _activation_request(**{field_name: invalid})


def test_activation_result_invariants_and_sensitive_repr_are_exact() -> None:
    request = _activation_request()
    unavailable = VerifiedSelfRegistrationActivationResult(
        outcome="unavailable",
        authorization_attempt_id=None,
        user_id=None,
        external_identity_id=None,
        session_id=None,
        activated_at=None,
        session_created_at=None,
        idle_expires_at=None,
        absolute_expires_at=None,
        replayed=False,
    )
    assert unavailable.outcome == "unavailable"
    with pytest.raises(ValueError, match="empty"):
        VerifiedSelfRegistrationActivationResult(
            outcome="unavailable",
            authorization_attempt_id=request.authorization_attempt_id,
            user_id=None,
            external_identity_id=None,
            session_id=None,
            activated_at=None,
            session_created_at=None,
            idle_expires_at=None,
            absolute_expires_at=None,
            replayed=False,
        )
    rendered = repr(request)
    for private_value in (
        request.provider_subject,
        request.normalized_email,
        str(request.identity_lock_key),
        str(request.authorization_attempt_id),
        str(request.user_id),
    ):
        assert private_value not in rendered


def test_records_have_exact_fields_and_normalize_timestamps() -> None:
    offset = timezone(timedelta(hours=8))
    created = datetime(2026, 8, 30, 12, 0, tzinfo=offset)
    attempt_id = uuid4()
    create = OidcAuthorizationAttemptCreateResult(
        authorization_attempt_id=attempt_id,
        created_at=created,
        expires_at=created + timedelta(minutes=8),
        replayed=False,
    )
    consume = OidcAuthorizationAttemptConsumeResult(
        outcome="consumed",
        authorization_attempt_id=attempt_id,
        provider_issuer="https://issuer.invalid/",
        client_identity="client",
        intent="sign_in",
        nonce_digest=bytes(bytearray(b"n" * 32)),
        sealed_pkce_verifier=bytes([1]) + b"v" * 60,
        sealing_key_id="key_1",
        return_destination="home",
        created_at=created,
        expires_at=created + timedelta(minutes=8),
        consumed_at=created + timedelta(minutes=1),
    )
    failure = OidcAuthorizationAttemptFailureResult(
        outcome="failed",
        failed_at=created,
        replayed=False,
    )
    cleanup = OidcAuthorizationAttemptCleanupResult(deleted_count=500)

    assert create.created_at.tzinfo is UTC
    assert consume.consumed_at is not None and consume.consumed_at.tzinfo is UTC
    assert failure.failed_at is not None and failure.failed_at.tzinfo is UTC
    assert cleanup.deleted_count == 500
    for record in (create, consume, failure, cleanup):
        assert not hasattr(record, "__dict__")
        with pytest.raises(FrozenInstanceError):
            setattr(record, fields(record)[0].name, None)


def test_unavailable_results_are_generic_and_sensitive_repr_is_redacted() -> None:
    unavailable = OidcAuthorizationAttemptConsumeResult(
        outcome="unavailable",
        authorization_attempt_id=None,
        provider_issuer=None,
        client_identity=None,
        intent=None,
        nonce_digest=None,
        sealed_pkce_verifier=None,
        sealing_key_id=None,
        return_destination=None,
        created_at=None,
        expires_at=None,
        consumed_at=None,
    )
    rendered = repr(
        OidcAuthorizationAttemptConsumeResult(
            outcome="consumed",
            authorization_attempt_id=uuid4(),
            provider_issuer="private-issuer",
            client_identity="private-client",
            intent="sign_up",
            nonce_digest=b"n" * 32,
            sealed_pkce_verifier=bytes([1]) + b"v" * 60,
            sealing_key_id="private-key",
            return_destination="home",
            created_at=datetime.now(UTC),
            expires_at=datetime.now(UTC),
            consumed_at=datetime.now(UTC),
        )
    )
    assert unavailable.outcome == "unavailable"
    assert "private-issuer" not in rendered
    assert "private-client" not in rendered
    assert "private-key" not in rendered
    assert "b'nnn" not in rendered


def test_invalid_record_states_and_naive_datetimes_are_rejected() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        OidcAuthorizationAttemptCreateResult(
            authorization_attempt_id=uuid4(),
            created_at=datetime(2026, 8, 30),
            expires_at=datetime(2026, 8, 30),
            replayed=False,
        )
    with pytest.raises(ValueError, match="empty"):
        OidcAuthorizationAttemptConsumeResult(
            outcome="unavailable",
            authorization_attempt_id=uuid4(),
            provider_issuer=None,
            client_identity=None,
            intent=None,
            nonce_digest=None,
            sealed_pkce_verifier=None,
            sealing_key_id=None,
            return_destination=None,
            created_at=None,
            expires_at=None,
            consumed_at=None,
        )
    with pytest.raises(ValueError):
        OidcAuthorizationAttemptCleanupResult(deleted_count=501)


def test_provider_neutral_module_has_no_sqlalchemy_or_crypto_surface() -> None:
    forbidden = {
        "Engine",
        "Session",
        "SQLAlchemyError",
        "create_engine",
        "encrypt",
        "decrypt",
        "hmac",
    }
    assert forbidden.isdisjoint(vars(auth))
