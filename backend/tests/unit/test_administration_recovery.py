"""Manual recovery domain/adapter boundary checks; no live provider or database."""

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.administration_recovery import (
    MANUAL_RECOVERY_VERSION,
    ManualRecoveryPreview,
    ManualRecoveryReceipt,
    ManualRecoveryRequest,
    ManualRecoveryTarget,
)
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.storage.persistence_errors import PersistenceOperationError

if TYPE_CHECKING:
    from test_postgresql_administration import PROOF, fixture
else:
    from tests.unit.test_postgresql_administration import PROOF, fixture

NOW = datetime(2026, 10, 11, tzinfo=UTC)
TARGET = ManualRecoveryTarget(
    incident_id=UUID(int=21),
    operation_kind="translation",
    operation_id=UUID(int=22),
    stage="translation",
)
PREVIEW = ManualRecoveryPreview(
    target=TARGET,
    owner_user_id=UUID(int=23),
    policy_version=MANUAL_RECOVERY_VERSION,
    enabled=True,
    observed_at=NOW,
    held_units=300,
    slot_released=True,
    response_available=True,
    automatic_active=False,
    manual_requests=0,
    pending_request=False,
    next_allowed_at=None,
    snapshot_sha256="a" * 64,
)
REQUEST = ManualRecoveryRequest(
    request_id=UUID(int=24),
    target=TARGET,
    snapshot_sha256=PREVIEW.snapshot_sha256,
    reason="support_review",
)
RECEIPT = ManualRecoveryReceipt(
    request_id=REQUEST.request_id,
    target=TARGET,
    owner_user_id=PREVIEW.owner_user_id,
    policy_version=MANUAL_RECOVERY_VERSION,
    reason=REQUEST.reason,
    attempt=1,
    held_units=300,
    requested_at=NOW,
    expires_at=NOW + timedelta(minutes=5),
)


@pytest.mark.parametrize(
    "change,refusal",
    [
        ({}, None),
        ({"enabled": False}, "disabled"),
        ({"slot_released": False}, "execution_active"),
        ({"held_units": 0}, "no_held_cost"),
        ({"response_available": False}, "response_unavailable"),
        ({"automatic_active": True}, "automatic_recovery_active"),
        (
            {
                "manual_requests": 1,
                "pending_request": True,
                "next_allowed_at": NOW + timedelta(hours=1),
            },
            "already_requested",
        ),
        (
            {"manual_requests": 4, "next_allowed_at": NOW - timedelta(seconds=1)},
            "review_limit",
        ),
        (
            {"manual_requests": 1, "next_allowed_at": NOW + timedelta(seconds=1)},
            "review_cooldown",
        ),
        ({"manual_requests": 1, "next_allowed_at": NOW}, None),
    ],
)
def test_exact_eligibility_boundaries(
    change: dict[str, Any], refusal: str | None
) -> None:
    state = ManualRecoveryPreview.model_validate({**PREVIEW.model_dump(), **change})
    assert state.refusal == refusal


@pytest.mark.parametrize("field", ["response_id", "actual_cost", "owner", "prompt"])
def test_browser_cannot_supply_provider_evidence_or_choose_owner(field: str) -> None:
    with pytest.raises(ValidationError):
        ManualRecoveryRequest.model_validate({**REQUEST.model_dump(), field: "forged"})


@pytest.mark.parametrize(
    "change",
    [
        {"operation_kind": "research"},
        {"stage": "extraction"},
        {"operation_id": UUID(int=0)},
        {"incident_id": UUID(int=0)},
    ],
)
def test_reject_mismatched_or_empty_target(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ManualRecoveryTarget.model_validate({**TARGET.model_dump(), **change})


@pytest.mark.parametrize(
    "change",
    [
        {"held_units": 0},
        {"expires_at": NOW},
        {"expires_at": NOW + timedelta(minutes=5, microseconds=1)},
        {"requested_at": NOW.replace(tzinfo=None)},
        {"attempt": 0},
        {"attempt": 5},
    ],
)
def test_receipt_cannot_claim_unbounded_authority(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ManualRecoveryReceipt.model_validate({**RECEIPT.model_dump(), **change})


def test_adapter_uses_current_actor_and_exact_target() -> None:
    store, _, session = fixture(PREVIEW.model_dump(mode="json"))
    with authorization_scope(PROOF):
        assert store.read_recovery(TARGET) == PREVIEW
    assert session.scalar.call_args.args[1]["owner"] == PROOF.owner
    session.scalar.return_value = RECEIPT.model_dump(mode="json")
    with authorization_scope(PROOF):
        assert store.request_recovery(REQUEST) == RECEIPT
    assert session.scalar.call_args.args[1] == dict(
        owner=PROOF.owner,
        request=REQUEST.request_id,
        incident=TARGET.incident_id,
        kind=TARGET.operation_kind,
        operation=TARGET.operation_id,
        stage=TARGET.stage,
        snapshot=REQUEST.snapshot_sha256,
        reason=REQUEST.reason,
    )


@pytest.mark.parametrize(
    "field,value", [("reason", "provider_recovered"), ("request_id", str(UUID(int=99)))]
)
def test_mismatched_receipt_rolls_back(field: str, value: str) -> None:
    store, _, session = fixture({**RECEIPT.model_dump(mode="json"), field: value})
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        store.request_recovery(REQUEST)
    assert (
        session.begin.return_value.__exit__.call_args.args[0]
        is PersistenceOperationError
    )


def test_mismatched_preview_target_rolls_back() -> None:
    target = {**TARGET.model_dump(mode="json"), "operation_id": str(UUID(int=99))}
    store, _, _ = fixture({**PREVIEW.model_dump(mode="json"), "target": target})
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        store.read_recovery(TARGET)
