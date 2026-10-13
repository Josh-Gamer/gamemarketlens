"""Forged collection completion must not escape the application receipt boundary."""

import json
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.collection_receipt import (
    CollectionObservation,
    CollectionReceipt,
)
from game_market_intel.research_reports.competition_receipt import (
    CompetitionReceipt,
    collection_unresolved,
)

if TYPE_CHECKING:
    from test_competition_transport import plan
    from test_strategy_core import NOW
else:
    from tests.unit.test_competition_transport import plan
    from tests.unit.test_strategy_core import NOW


def receipt() -> CompetitionReceipt:
    current = plan()
    return CompetitionReceipt(
        run_id=uuid4(),
        owner_user_id=current.model_plan.owner_user_id,
        report_id="report-0123456789ab",
        binding_sha256="a" * 64,
        plan=current,
        state="reserved",
        synthesis_state="reserved",
        review_state="reserved",
        synthesis_reserved=current.model_plan.cost.reserve("extraction"),
        review_reserved=current.model_plan.cost.reserve("synthesis"),
        synthesis_spent=None,
        review_spent=None,
        slot_released=False,
        created_at=NOW,
        updated_at=NOW,
        artifact_sha256=None,
        collection_receipts=tuple(CollectionReceipt(call=c) for c in current.calls),
    )


@pytest.mark.parametrize(
    "change",
    [
        {"slot_released": True},
        {"state": "failed"},
        {"synthesis_state": "dispatched"},
        {"synthesis_reserved": 1},
        {"owner_user_id": str(uuid4())},
        {"collection_receipts": []},
        {"credential_digest": "must-not-reach-reader"},
    ],
)
def test_closed_receipt_rejects_forged_release_and_authority(
    change: dict[str, Any],
) -> None:
    original = receipt()
    payload = original.model_dump(mode="json")
    payload.update(change)
    with pytest.raises(ValidationError):
        CompetitionReceipt.model_validate_json(json.dumps(payload))
    assert not original.slot_released


@pytest.mark.parametrize("mutation", ["hash", "missing", "duplicate", "reorder"])
def test_collection_inventory_must_equal_the_bound_plan(mutation: str) -> None:
    payload = receipt().model_dump(mode="json")
    rows = payload["collection_receipts"]
    if mutation == "hash":
        rows[0]["call"]["request_sha256"] = "b" * 64
    elif mutation == "missing":
        rows.pop()
    elif mutation == "duplicate":
        rows[-1] = rows[0]
    else:
        rows.reverse()
    with pytest.raises(ValidationError):
        CompetitionReceipt.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize("cleanup_status", [None, 200, 503])
def test_known_token_keeps_custody_until_confirmed_cleanup(
    cleanup_status: int | None,
) -> None:
    original = receipt()
    rows = list(original.collection_receipts)

    def settled(row: CollectionReceipt, status: int) -> CollectionReceipt:
        return (
            row.advance("dispatched")
            .advance(
                "returned",
                observation=CollectionObservation(
                    status_code=status,
                    received_bytes=10,
                    body_complete=True,
                    elapsed_ms=1,
                ),
            )
            .advance("settled")
        )

    rows[0] = settled(rows[0], 200)
    rows[1] = rows[1].advance("released")
    rows[2] = rows[2].advance("released")
    rows[3] = (
        settled(rows[3], cleanup_status)
        if cleanup_status is not None
        else rows[3].advance("released")
    )
    rows[4] = rows[4].advance("released")
    assert collection_unresolved(tuple(rows)) is (cleanup_status != 200)
    payload = original.model_dump(mode="json")
    payload.update(
        state="failed",
        slot_released=True,
        synthesis_state="released",
        review_state="released",
        collection_receipts=[row.model_dump(mode="json") for row in rows],
    )
    if cleanup_status == 200:
        assert CompetitionReceipt.model_validate_json(json.dumps(payload)).slot_released
    else:
        with pytest.raises(ValidationError):
            CompetitionReceipt.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize("replacement", [False, True])
def test_isolated_execution_retains_unknown_source_receipt(replacement: bool) -> None:
    original = receipt()
    rows = list(original.collection_receipts)
    rows[0] = rows[0].advance("dispatched")
    payload = original.model_dump(mode="json")
    payload.update(
        state="uncertain",
        slot_released=True,
        replacement_allowed=replacement,
        synthesis_state="released",
        review_state="released",
        collection_receipts=[row.model_dump(mode="json") for row in rows],
    )
    isolated = CompetitionReceipt.model_validate_json(json.dumps(payload))
    assert isolated.slot_released and isolated.replacement_allowed is replacement
    assert collection_unresolved(isolated.collection_receipts)
    assert isolated.collection_receipts[0].state == "dispatched"
    assert isolated.collection_receipts[0].spent_usd_nano is None
    assert isolated.synthesis_spent is isolated.review_spent is None
    assert isolated.artifact_sha256 is None
    assert isolated.plan.reservation_usd_nano == original.plan.reservation_usd_nano


@pytest.mark.parametrize("mutation", ["active", "failed", "model", "usage"])
def test_isolation_does_not_forge_completion_or_model_admission(mutation: str) -> None:
    payload = receipt().model_dump(mode="json")
    payload.update(
        state="uncertain",
        slot_released=True,
        replacement_allowed=True,
        synthesis_state="released",
        review_state="released",
    )
    payload["collection_receipts"][0]["state"] = "dispatched"
    if mutation == "active":
        payload["slot_released"] = False
    elif mutation == "failed":
        payload["state"] = "failed"
    elif mutation == "model":
        payload["synthesis_state"] = "dispatched"
    else:
        payload["synthesis_spent"] = 0
    with pytest.raises(ValidationError):
        CompetitionReceipt.model_validate_json(json.dumps(payload))
