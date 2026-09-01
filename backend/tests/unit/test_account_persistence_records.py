from __future__ import annotations

import dataclasses
import inspect
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pytest

import game_market_intel.storage.account_records as account_records
from game_market_intel.storage.account_records import (
    ApplicationSessionRecord,
    AuthenticatedApplicationSessionSummary,
    ExternalIdentityRecord,
    JsonValue,
    UserRecord,
)

type AccountRecord = UserRecord | ExternalIdentityRecord | ApplicationSessionRecord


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


def test_exact_three_records_are_frozen_slotted_dataclasses() -> None:
    records = _records()
    assert tuple(type(record).__name__ for record in records) == (
        "UserRecord",
        "ExternalIdentityRecord",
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
    (_naive_user, _naive_identity, _naive_session),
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
    assert not hasattr(account_records, "InvitationRecord")


def test_authenticated_session_summary_is_exact_private_frozen_and_slotted() -> None:
    created_at = datetime(2026, 9, 1, 8, tzinfo=timezone(timedelta(hours=8)))
    session_id = uuid4()
    summary = AuthenticatedApplicationSessionSummary(
        session_id=session_id,
        created_at=created_at,
        last_seen_at=created_at + timedelta(minutes=1),
        idle_expires_at=created_at + timedelta(hours=1),
        absolute_expires_at=created_at + timedelta(days=30),
        browser_family="chrome",
        operating_system_family="windows",
    )
    assert tuple(field.name for field in dataclasses.fields(type(summary))) == (
        "session_id",
        "created_at",
        "last_seen_at",
        "idle_expires_at",
        "absolute_expires_at",
        "browser_family",
        "operating_system_family",
    )
    assert summary.created_at.tzinfo is UTC
    assert summary.last_seen_at.tzinfo is UTC
    assert summary.idle_expires_at.tzinfo is UTC
    assert summary.absolute_expires_at.tzinfo is UTC
    assert str(session_id) not in repr(summary)
    assert not hasattr(summary, "__dict__")
    with pytest.raises(dataclasses.FrozenInstanceError):
        summary.browser_family = "edge"  # type: ignore[misc]
    forbidden = {
        "user_id",
        "session_token_hash",
        "raw_token",
        "key_id",
        "rotation_counter",
        "revoked_at",
        "revocation_reason",
        "safe_client_metadata",
        "current",
    }
    assert forbidden.isdisjoint(summary.__dataclass_fields__)


@pytest.mark.parametrize(
    ("field_name", "invalid"),
    (
        ("session_id", "not-a-uuid"),
        ("created_at", datetime(2026, 9, 1)),
        ("last_seen_at", datetime(2026, 9, 1)),
        ("idle_expires_at", datetime(2026, 9, 1)),
        ("absolute_expires_at", datetime(2026, 9, 1)),
        ("browser_family", "netscape"),
        ("operating_system_family", "beos"),
    ),
)
def test_authenticated_session_summary_rejects_invalid_values(
    field_name: str,
    invalid: object,
) -> None:
    created_at = datetime(2026, 9, 1, tzinfo=UTC)
    values: dict[str, object] = {
        "session_id": uuid4(),
        "created_at": created_at,
        "last_seen_at": created_at,
        "idle_expires_at": created_at + timedelta(hours=1),
        "absolute_expires_at": created_at + timedelta(days=1),
        "browser_family": None,
        "operating_system_family": None,
    }
    values[field_name] = invalid
    with pytest.raises(ValueError):
        AuthenticatedApplicationSessionSummary(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "timestamps",
    (
        (2, 1, 3, 4),
        (0, 1, 0, 4),
        (0, 1, 5, 4),
        (0, 5, 3, 4),
        (0, 0, 1, 0),
    ),
)
def test_authenticated_session_summary_rejects_temporal_invariant_violations(
    timestamps: tuple[int, int, int, int],
) -> None:
    base = datetime(2026, 9, 1, tzinfo=UTC)
    created, seen, idle, absolute = timestamps
    with pytest.raises(ValueError):
        AuthenticatedApplicationSessionSummary(
            session_id=uuid4(),
            created_at=base + timedelta(hours=created),
            last_seen_at=base + timedelta(hours=seen),
            idle_expires_at=base + timedelta(hours=idle),
            absolute_expires_at=base + timedelta(hours=absolute),
            browser_family=None,
            operating_system_family=None,
        )
