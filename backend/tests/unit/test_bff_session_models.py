from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_session_models import (
    BffAnonymousData,
    BffAuthenticatedData,
    BffCompletedData,
    BffError,
    BffInventoryData,
    BffInventorySummary,
    BffSessionEnvelope,
    BffSessionSummary,
    session_summary,
)
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)

NOW = datetime(2026, 9, 10, tzinfo=UTC)


def summary() -> BffSessionSummary:
    return session_summary(
        SafeAuthenticatedSessionContext(
            UUID(int=456),
            "operator_admin",
            UUID(int=123),
            NOW - timedelta(days=1),
            NOW,
            NOW + timedelta(hours=12),
            NOW + timedelta(days=1),
        )
    )


def test_closed_safe_projection_does_not_publish_owner_or_operator_claim() -> None:
    projected = summary()
    assert set(projected.model_dump()) == {
        "session_id",
        "created_at",
        "last_seen_at",
        "idle_expires_at",
        "absolute_expires_at",
    }
    token = "c1.c." + "a" * 43
    envelope = BffSessionEnvelope(
        data=BffAuthenticatedData(session=projected, csrf_token=token)
    )
    serialized = envelope.model_dump_json()
    assert str(UUID(int=456)) not in serialized
    assert "operator_admin" not in serialized
    assert token not in repr(envelope)
    assert envelope.model_dump(mode="json")["warnings"] == []
    assert envelope.model_dump(mode="json")["errors"] == []


@pytest.mark.parametrize(
    "extra",
    ["session_cookie", "raw_token", "user_id", "email", "subject", "proof", "digest"],
)
def test_projection_refuses_extra_fields_without_echo(extra: str) -> None:
    with pytest.raises(ValidationError) as error:
        BffSessionSummary(**(summary().model_dump() | {extra: "private-input"}))
    assert "private-input" not in str(error.value)


@pytest.mark.parametrize(
    "value", [None, {}, {"unknown": True}, {"authenticated": True}]
)
def test_envelope_refuses_open_or_inconsistent_data(value: object) -> None:
    with pytest.raises(ValidationError):
        BffSessionEnvelope(data=value)  # type: ignore[arg-type]


def test_inventory_requires_unique_ordered_sessions_and_one_current() -> None:
    first = BffInventorySummary(
        **summary().model_dump(),
        browser_family=None,
        operating_system_family=None,
        is_current=True,
    )
    BffInventoryData(sessions=(first,))
    for items in (
        (),
        (first, first),
        (first.model_copy(update={"is_current": False}),),
    ):
        with pytest.raises(ValidationError):
            BffInventoryData(sessions=items)
    second = BffInventorySummary(
        **(summary().model_dump() | {"session_id": UUID(int=122)}),
        browser_family="edge",
        operating_system_family="windows",
        is_current=False,
    )
    with pytest.raises(ValidationError):
        BffInventoryData(sessions=(first, second))
    BffInventoryData(sessions=(second, first))


def test_all_response_variants_are_closed() -> None:
    assert BffSessionEnvelope(data=BffAnonymousData()).model_dump(mode="json")[
        "data"
    ] == {"authenticated": False, "session": None, "csrf_token": None}
    for operation in ("logout", "revoke_other", "revoke_all"):
        BffSessionEnvelope(data=BffCompletedData(operation=operation))
    BffSessionEnvelope(data=None, errors=(BffError(code="service_unavailable"),))
    with pytest.raises(ValidationError):
        BffSessionEnvelope(
            data=BffAnonymousData(), errors=(BffError(code="forbidden"),)
        )
    with pytest.raises(ValidationError):
        BffError(code="database-private-detail")  # type: ignore[arg-type]
