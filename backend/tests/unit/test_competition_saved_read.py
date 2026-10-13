"""Saved B reads bind independent receipts without renewing execution authority."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.competition_snapshot import StoredCompetitionSnapshot
from game_market_intel.storage.report_extension_snapshot import StoredStrategyPayload

if TYPE_CHECKING:
    from test_owned_competition_models import ModelOwner
else:
    from tests.unit.test_owned_competition_models import ModelOwner


@pytest.fixture(scope="module")
def saved() -> ModelOwner:
    async def prepare() -> ModelOwner:
        owner = ModelOwner()
        await owner.prepare()
        await owner.models()
        return owner

    return asyncio.run(prepare())


def snapshot(owner: ModelOwner) -> StoredCompetitionSnapshot:
    assert owner.payload is not None and owner.saved_bytes is not None
    return StoredCompetitionSnapshot(
        StoredStrategyPayload.capture(owner.saved_bytes),
        owner.payload,
        owner.current,
        owner.product,
    )


def test_saved_read_accepts_after_execution_expiry_without_new_dispatch(
    saved: ModelOwner,
) -> None:
    assert saved.model is not None
    captured = snapshot(saved)
    before = (list(saved.actions), list(saved.model_actions), saved.commits)
    later = saved.model.plan.expires_at + timedelta(seconds=1)
    result = captured.validate(saved.current.report_id, saved.model, now=later)
    assert saved.collected is not None
    assert result.artifact.bundle == saved.collected.bundle
    assert (saved.actions, saved.model_actions, saved.commits) == before


def test_retention_expiry_still_refuses_saved_read(saved: ModelOwner) -> None:
    assert saved.model is not None
    with pytest.raises(ValueError, match="retention|retained|expired"):
        snapshot(saved).validate(
            saved.current.report_id,
            saved.model,
            now=saved.current.plan.profiles[0].retention_until,
        )


@pytest.mark.parametrize(
    "change",
    [
        "source_bytes",
        "artifact_bytes",
        "source_hash",
        "model_hash",
        "owner",
        "run",
        "binding",
        "plan",
        "product_owner",
        "routing",
        "reports",
    ],
)
def test_saved_read_rejects_crossed_or_tampered_proof(
    saved: ModelOwner, change: str
) -> None:
    assert saved.model is not None
    captured, model = snapshot(saved), saved.model
    if change == "source_bytes":
        captured = replace(
            captured, collection_payload=captured.collection_payload + b" "
        )
    elif change == "artifact_bytes":
        captured = replace(
            captured,
            artifact=replace(
                captured.artifact, payload=captured.artifact.payload + b" "
            ),
        )
    elif change == "source_hash":
        captured = replace(
            captured,
            collection=captured.collection.model_copy(
                update={"bundle_sha256": "f" * 64}
            ),
        )
    elif change == "model_hash":
        model = model.model_copy(update={"artifact_sha256": "f" * 64})
    elif change == "owner":
        model = model.model_copy(update={"owner_user_id": UUID(int=909)})
    elif change == "run":
        model = model.model_copy(update={"run_id": UUID(int=909)})
    elif change == "binding":
        model = model.model_copy(update={"binding_sha256": "f" * 64})
    elif change == "plan":
        model = model.model_copy(
            update={
                "plan": model.plan.model_copy(
                    update={"expires_at": model.plan.expires_at + timedelta(seconds=1)}
                )
            }
        )
    elif change == "product_owner":
        captured = replace(
            captured, product=replace(captured.product, owner_user_id=UUID(int=909))
        )
    elif change == "routing":
        captured = replace(
            captured, artifact=replace(captured.artifact, competition=False)
        )
    else:
        captured = replace(captured, artifact=replace(captured.artifact, reports=()))
    with pytest.raises(ResearchCostUnavailable):
        captured.validate(saved.current.report_id, model, now=saved.clock)


def test_old_combined_receipt_path_is_not_relaxed(saved: ModelOwner) -> None:
    assert saved.model is not None
    with pytest.raises(ResearchCostUnavailable):
        snapshot(saved).artifact.validate(saved.current.report_id, saved.model)
