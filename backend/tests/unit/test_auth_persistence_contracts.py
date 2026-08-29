from __future__ import annotations

from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

import pytest

import game_market_intel.storage.auth as auth
from game_market_intel.storage.auth import (
    AuthPersistenceGateway,
    AuthPersistenceUnitOfWork,
    OidcAuthorizationAttemptCleanupResult,
    OidcAuthorizationAttemptConsumeResult,
    OidcAuthorizationAttemptCreateResult,
    OidcAuthorizationAttemptFailureResult,
)


def _public_members(protocol: type[object]) -> set[str]:
    return {name for name in vars(protocol) if not name.startswith("_")}


def test_protocol_surfaces_are_exact_and_function_only() -> None:
    assert _public_members(AuthPersistenceGateway) == {
        "create_oidc_authorization_attempt",
        "consume_oidc_authorization_attempt",
        "record_oidc_authorization_attempt_failure",
        "cleanup_oidc_authorization_attempts",
    }
    assert _public_members(AuthPersistenceUnitOfWork) == {
        "gateway",
        "commit",
        "rollback",
    }
    forbidden = {"engine", "execute", "session", "users", "accounts", "provider"}
    assert forbidden.isdisjoint(vars(AuthPersistenceUnitOfWork))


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
