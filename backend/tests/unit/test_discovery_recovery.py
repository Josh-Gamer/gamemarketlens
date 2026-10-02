"""Recovery review must preserve uncertainty and reject stale operator consent."""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.identity.discovery_recovery import (
    CLEANUP_WINDOW_US,
    REVIEW_LIFETIME_US,
    DiscoveryRecoveryReview,
    DiscoveryRecoverySnapshot,
    confirm_discovery_recovery,
    review_discovery_recovery,
)

T0 = 1_790_931_200_000_000
DIAGNOSTIC = UUID("00000000-0000-0000-0000-000000000009")


def snapshot(**changes: Any) -> DiscoveryRecoverySnapshot:
    value: dict[str, Any] = {
        "trial_id": str(UUID(int=1)),
        "owner_user_id": str(UUID(int=2)),
        "operation_id": str(UUID(int=3)),
        "admitted_at_us": T0,
        "closed": True,
        "failed": True,
        "permits": [
            {
                "permit_id": str(UUID(int=4)),
                "provider": "igdb",
                "request_key": "token",
                "dispatched_at_us": T0 + 1_000_000,
                "maximum_bytes": 8192,
                "completed": True,
                "response_observed": False,
                "received_bytes": None,
            }
        ],
    }
    value.update(changes)
    return DiscoveryRecoverySnapshot.model_validate_json(json.dumps(value))


def confirm(review: DiscoveryRecoveryReview, **changes: Any) -> object:
    values: dict[str, Any] = {
        "diagnostic_id": DIAGNOSTIC,
        "accepted_residual": review.residual,
        "confirmed_at_us": review.reviewed_at_us + 1,
        "ingress_quiesced": True,
        "active_operations": 0,
    }
    values.update(changes)
    return confirm_discovery_recovery(review, review.snapshot, **values)


def test_unknown_token_stays_unknown_after_review_and_confirmation() -> None:
    original = snapshot()
    before = original.model_dump_json()
    review = review_discovery_recovery(original, observed_at_us=T0 + 30_000_000)
    assert review.residual == "token_cleanup_unproven"
    decision = confirm(review)
    assert decision is not None
    assert original.failed and original.closed
    assert original.model_dump_json() == before
    assert not original.permits[0].response_observed
    assert original.permits[0].received_bytes is None


def test_observed_revoke_bytes_are_not_proof_of_successful_revocation() -> None:
    permits = snapshot().model_dump(mode="json")["permits"]
    permits.append(
        {
            **permits[0],
            "permit_id": str(UUID(int=5)),
            "request_key": "revoke",
            "maximum_bytes": 1024,
            "response_observed": True,
            "received_bytes": 100,
            "dispatched_at_us": T0 + 22_000_000,
        }
    )
    review = review_discovery_recovery(
        snapshot(permits=permits), observed_at_us=T0 + 30_000_000
    )
    assert review.residual == "token_cleanup_unproven"
    with pytest.raises(ValueError, match="confirmation"):
        confirm(review, accepted_residual="no_token_dispatched")


def test_credential_free_failure_does_not_invent_token_dispatch() -> None:
    value = snapshot().model_dump(mode="json")
    permit = value["permits"][0]
    permit.update(
        provider="wikidata",
        request_key="wikidata:search",
        maximum_bytes=131072,
    )
    review = review_discovery_recovery(
        snapshot(**value), observed_at_us=T0 + 30_000_000
    )
    assert review.residual == "no_token_dispatched"


@pytest.mark.parametrize("changes", [{"closed": False}, {"failed": False}])
def test_active_or_successful_operation_is_not_eligible(
    changes: dict[str, Any],
) -> None:
    with pytest.raises(ValueError, match="not eligible"):
        review_discovery_recovery(snapshot(**changes), observed_at_us=T0 + 30_000_000)


def test_unfinished_permit_is_not_recovered_even_after_a_long_wait() -> None:
    permits = snapshot().model_dump(mode="json")["permits"]
    permits[0]["completed"] = False
    with pytest.raises(ValueError, match="not eligible"):
        review_discovery_recovery(
            snapshot(permits=permits), observed_at_us=T0 + 86_400_000_000
        )


def test_cleanup_deadline_cannot_be_shortened() -> None:
    with pytest.raises(ValueError, match="not eligible"):
        review_discovery_recovery(snapshot(), observed_at_us=T0 + CLEANUP_WINDOW_US - 1)
    assert review_discovery_recovery(snapshot(), observed_at_us=T0 + CLEANUP_WINDOW_US)


@pytest.mark.parametrize(
    "changes",
    [
        {"ingress_quiesced": False},
        {"active_operations": 1},
        {"active_operations": -1},
        {"active_operations": False},
        {"active_operations": 0.0},
        {"diagnostic_id": UUID(int=0)},
        {"confirmed_at_us": T0 + 29_999_999},
        {"confirmed_at_us": T0 + 30_000_000 + REVIEW_LIFETIME_US},
    ],
)
def test_confirmation_requires_fresh_quiesced_exact_context(
    changes: dict[str, Any],
) -> None:
    review = review_discovery_recovery(snapshot(), observed_at_us=T0 + 30_000_000)
    with pytest.raises(ValueError):
        confirm(review, **changes)


@pytest.mark.parametrize(
    "changes",
    [
        {"owner_user_id": str(UUID(int=12))},
        {"trial_id": str(UUID(int=13))},
        {"operation_id": str(UUID(int=14))},
        {"admitted_at_us": T0 - 1},
    ],
)
def test_review_cannot_be_replayed_for_another_identity(
    changes: dict[str, Any],
) -> None:
    review = review_discovery_recovery(snapshot(), observed_at_us=T0 + 30_000_000)
    with pytest.raises(ValueError, match="preconditions"):
        confirm_discovery_recovery(
            review,
            snapshot(**changes),
            diagnostic_id=DIAGNOSTIC,
            accepted_residual=review.residual,
            confirmed_at_us=T0 + 30_000_001,
            ingress_quiesced=True,
            active_operations=0,
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"provider": "wikidata"},
        {"maximum_bytes": 8193},
        {"received_bytes": 1},
        {"response_observed": True},
        {"completed": False, "response_observed": True, "received_bytes": 1},
        {"response_observed": True, "received_bytes": 8193},
        {"dispatched_at_us": T0 - 1},
        {"dispatched_at_us": T0 + 20_000_000},
        {"permit_id": str(UUID(int=0))},
        {"raw_response": "must not enter recovery receipts"},
    ],
)
def test_invalid_or_secret_bearing_receipt_is_rejected(
    changes: dict[str, Any],
) -> None:
    permits = snapshot().model_dump(mode="json")["permits"]
    permits[0].update(changes)
    with pytest.raises(ValidationError):
        snapshot(permits=permits)


def test_duplicate_receipt_is_not_counted_as_independent_evidence() -> None:
    permits = snapshot().model_dump(mode="json")["permits"]
    with pytest.raises(ValidationError, match="duplicated"):
        snapshot(permits=permits + permits)


def test_review_rejects_modified_hash_and_understated_uncertainty() -> None:
    review = review_discovery_recovery(snapshot(), observed_at_us=T0 + 30_000_000)
    for changes in (
        {"snapshot_sha256": "0" * 64},
        {"residual": "no_token_dispatched"},
        {"token": "must not enter recovery review"},
    ):
        value = review.model_dump(mode="json") | changes
        with pytest.raises(ValidationError):
            DiscoveryRecoveryReview.model_validate_json(json.dumps(value))


def test_changed_observation_invalidates_the_operator_review() -> None:
    review = review_discovery_recovery(snapshot(), observed_at_us=T0 + 30_000_000)
    permits = snapshot().model_dump(mode="json")["permits"]
    permits[0].update(response_observed=True, received_bytes=120)
    with pytest.raises(ValueError, match="preconditions"):
        confirm_discovery_recovery(
            review,
            snapshot(permits=permits),
            diagnostic_id=DIAGNOSTIC,
            accepted_residual=review.residual,
            confirmed_at_us=T0 + 30_000_001,
            ingress_quiesced=True,
            active_operations=0,
        )
