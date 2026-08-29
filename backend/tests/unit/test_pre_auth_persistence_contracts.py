from __future__ import annotations

from collections.abc import Callable
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

import pytest

from game_market_intel.storage.pre_auth import (
    PreAuthApplicationSessionProjection,
    PreAuthExternalIdentityProjection,
    PreAuthInvitationProjection,
    PreAuthPersistenceUnitOfWork,
    PreAuthResolver,
)


def _field_names(
    record_type: type[PreAuthExternalIdentityProjection]
    | type[PreAuthInvitationProjection]
    | type[PreAuthApplicationSessionProjection],
) -> tuple[str, ...]:
    return tuple(field.name for field in fields(record_type))


def _public_members(protocol: type[object]) -> set[str]:
    return {name for name in vars(protocol) if not name.startswith("_")}


def test_projection_fields_are_exact_and_secret_minimized() -> None:
    assert _field_names(PreAuthExternalIdentityProjection) == (
        "external_identity_id",
        "user_id",
        "user_role",
        "user_status",
        "user_updated_at",
        "user_deleted_at",
    )
    assert _field_names(PreAuthInvitationProjection) == (
        "invitation_id",
        "invited_email",
        "created_at",
        "expires_at",
        "consumed_at",
        "consumed_by_user_id",
        "revoked_at",
    )
    assert _field_names(PreAuthApplicationSessionProjection) == (
        "session_id",
        "user_id",
        "created_at",
        "last_seen_at",
        "idle_expires_at",
        "absolute_expires_at",
        "revoked_at",
        "user_role",
        "user_status",
        "user_updated_at",
        "user_deleted_at",
    )
    forbidden = {
        "issuer",
        "subject",
        "normalized_email",
        "token_hash",
        "safe_client_metadata",
        "revocation_reason",
        "cookie",
        "credential",
    }
    for record_type in (
        PreAuthExternalIdentityProjection,
        PreAuthInvitationProjection,
        PreAuthApplicationSessionProjection,
    ):
        assert not (forbidden & set(_field_names(record_type)))


def test_projection_timestamps_normalize_to_utc_and_records_are_immutable() -> None:
    offset = timezone(timedelta(hours=8))
    now = datetime(2026, 8, 29, 12, 0, tzinfo=offset)
    projection = PreAuthApplicationSessionProjection(
        session_id=uuid4(),
        user_id=uuid4(),
        created_at=now,
        last_seen_at=now,
        idle_expires_at=now + timedelta(hours=1),
        absolute_expires_at=now + timedelta(hours=2),
        revoked_at=None,
        user_role="user",
        user_status="active",
        user_updated_at=now,
        user_deleted_at=None,
    )

    assert projection.created_at.tzinfo is UTC
    assert projection.user_updated_at.tzinfo is UTC
    with pytest.raises(FrozenInstanceError):
        setattr(projection, "user_id", uuid4())


@pytest.mark.parametrize(
    "record_factory",
    [
        lambda naive: PreAuthExternalIdentityProjection(
            external_identity_id=uuid4(),
            user_id=uuid4(),
            user_role="user",
            user_status="active",
            user_updated_at=naive,
            user_deleted_at=None,
        ),
        lambda naive: PreAuthInvitationProjection(
            invitation_id=uuid4(),
            invited_email="private@example.invalid",
            created_at=naive,
            expires_at=naive,
            consumed_at=None,
            consumed_by_user_id=None,
            revoked_at=None,
        ),
        lambda naive: PreAuthApplicationSessionProjection(
            session_id=uuid4(),
            user_id=uuid4(),
            created_at=naive,
            last_seen_at=naive,
            idle_expires_at=naive,
            absolute_expires_at=naive,
            revoked_at=None,
            user_role="user",
            user_status="active",
            user_updated_at=naive,
            user_deleted_at=None,
        ),
    ],
)
def test_projection_records_reject_naive_timestamps(
    record_factory: Callable[[datetime], object],
) -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        record_factory(datetime(2026, 8, 29, 12, 0))


def test_invited_email_is_excluded_from_representation() -> None:
    now = datetime.now(UTC)
    projection = PreAuthInvitationProjection(
        invitation_id=uuid4(),
        invited_email="private@example.invalid",
        created_at=now,
        expires_at=now + timedelta(hours=1),
        consumed_at=None,
        consumed_by_user_id=None,
        revoked_at=None,
    )

    assert "private@example.invalid" not in repr(projection)


def test_pre_auth_interfaces_are_function_only() -> None:
    assert _public_members(PreAuthResolver) == {
        "resolve_application_session",
        "resolve_external_identity",
        "resolve_invitation",
    }
    assert _public_members(PreAuthPersistenceUnitOfWork) == {"resolver"}
    forbidden = {
        "application_sessions",
        "commit",
        "engine",
        "execute",
        "external_identities",
        "invitations",
        "rollback",
        "session",
        "users",
    }
    assert not (forbidden & set(vars(PreAuthPersistenceUnitOfWork)))
