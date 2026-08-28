from __future__ import annotations

import dataclasses
import inspect
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pytest

from game_market_intel.storage.account_records import (
    ApplicationSessionRecord,
    ExternalIdentityRecord,
    InvitationRecord,
    JsonValue,
    UserRecord,
)

type AccountRecord = (
    UserRecord | ExternalIdentityRecord | InvitationRecord | ApplicationSessionRecord
)


def _records() -> tuple[AccountRecord, ...]:
    created_at = datetime(2026, 8, 28, 10, tzinfo=timezone(timedelta(hours=8)))
    user_id = uuid4()
    return (
        UserRecord(user_id, "user", "active", created_at, created_at, None),
        ExternalIdentityRecord(
            uuid4(),
            user_id,
            "synthetic-issuer-marker",
            "synthetic-subject-marker",
            "synthetic-email-marker@example.invalid",
            True,
            created_at,
            created_at,
        ),
        InvitationRecord(
            uuid4(),
            "invitation-email-marker@example.invalid",
            b"invitation-token-hash-marker-32",
            created_at,
            created_at + timedelta(days=1),
            None,
            None,
            None,
        ),
        ApplicationSessionRecord(
            uuid4(),
            user_id,
            b"session-token-hash-marker-32byt",
            created_at,
            created_at,
            created_at + timedelta(hours=1),
            created_at + timedelta(hours=8),
            None,
            None,
            0,
            {"metadata-marker": ["nested-marker"]},
        ),
    )


def test_exact_four_records_are_frozen_slotted_dataclasses() -> None:
    records = _records()
    assert tuple(type(record).__name__ for record in records) == (
        "UserRecord",
        "ExternalIdentityRecord",
        "InvitationRecord",
        "ApplicationSessionRecord",
    )
    for record in records:
        assert dataclasses.is_dataclass(record)
        assert not hasattr(record, "__dict__")
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(record, "created_at", datetime.now(UTC))


def test_record_fields_are_exact() -> None:
    assert tuple(field.name for field in dataclasses.fields(UserRecord)) == (
        "user_id",
        "role",
        "status",
        "created_at",
        "updated_at",
        "deleted_at",
    )
    assert tuple(
        field.name for field in dataclasses.fields(ExternalIdentityRecord)
    ) == (
        "external_identity_id",
        "user_id",
        "issuer",
        "subject",
        "normalized_email",
        "email_verified",
        "created_at",
        "last_seen_at",
    )
    assert tuple(field.name for field in dataclasses.fields(InvitationRecord)) == (
        "invitation_id",
        "invited_email",
        "token_hash",
        "created_at",
        "expires_at",
        "consumed_at",
        "consumed_by_user_id",
        "revoked_at",
    )
    assert tuple(
        field.name for field in dataclasses.fields(ApplicationSessionRecord)
    ) == (
        "session_id",
        "user_id",
        "session_token_hash",
        "created_at",
        "last_seen_at",
        "idle_expires_at",
        "absolute_expires_at",
        "revoked_at",
        "revocation_reason",
        "rotation_counter",
        "safe_client_metadata",
    )


def test_all_timestamps_normalize_to_utc() -> None:
    for record in _records():
        for field in dataclasses.fields(record):
            value = getattr(record, field.name)
            if field.name.endswith("_at") and value is not None:
                assert value.tzinfo is UTC


def _naive_user() -> UserRecord:
    return UserRecord(
        uuid4(),
        "user",
        "active",
        datetime(2026, 8, 28, 10),
        datetime.now(UTC),
        None,
    )


def _naive_identity() -> ExternalIdentityRecord:
    return ExternalIdentityRecord(
        uuid4(),
        uuid4(),
        "issuer",
        "subject",
        None,
        False,
        datetime(2026, 8, 28, 10),
        datetime.now(UTC),
    )


def _naive_invitation() -> InvitationRecord:
    return InvitationRecord(
        uuid4(),
        "test@example.invalid",
        b"i" * 32,
        datetime(2026, 8, 28, 10),
        datetime.now(UTC),
        None,
        None,
        None,
    )


def _naive_session() -> ApplicationSessionRecord:
    return ApplicationSessionRecord(
        uuid4(),
        uuid4(),
        b"s" * 32,
        datetime(2026, 8, 28, 10),
        datetime.now(UTC),
        datetime.now(UTC),
        datetime.now(UTC),
        None,
        None,
        0,
        {},
    )


@pytest.mark.parametrize(
    "make_record",
    (_naive_user, _naive_identity, _naive_invitation, _naive_session),
)
def test_naive_timestamps_are_rejected(
    make_record: Callable[[], AccountRecord],
) -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        make_record()


def test_session_metadata_and_hash_bytes_are_defensively_copied() -> None:
    nested: list[JsonValue] = ["original"]
    source: dict[str, JsonValue] = {"outer": {"inner": nested}}
    token_hash = b"0123456789abcdef0123456789abcdef"
    now = datetime.now(UTC)
    record = ApplicationSessionRecord(
        uuid4(),
        uuid4(),
        token_hash,
        now,
        now,
        now + timedelta(hours=1),
        now + timedelta(hours=8),
        None,
        None,
        0,
        source,
    )
    nested.append("changed")

    assert record.safe_client_metadata["outer"] != source["outer"]
    assert record.session_token_hash == token_hash
    assert record.session_token_hash is not token_hash
    with pytest.raises(TypeError):
        record.safe_client_metadata["new"] = "value"  # type: ignore[index]


def test_repr_excludes_all_sensitive_record_fields() -> None:
    rendered = "\n".join(repr(record) for record in _records())
    for marker in (
        "token-hash-marker",
        "email-marker",
        "synthetic-issuer-marker",
        "synthetic-subject-marker",
        "metadata-marker",
        "nested-marker",
    ):
        assert marker not in rendered


def test_record_module_has_no_orm_or_api_model_ownership() -> None:
    source = Path(inspect.getfile(UserRecord)).read_text(encoding="utf-8")
    assert "sqlalchemy" not in source.lower()
    assert "pydantic" not in source.lower()
    assert "fastapi" not in source.lower()
