"""A/B originals retain exact versions, receipt identity and detached validation."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from typing import TYPE_CHECKING, Any
from unittest.mock import patch
from uuid import UUID

import pytest

from game_market_intel.research_reports.collection_receipt import (
    CollectionObservation,
    CollectionReceipt,
)
from game_market_intel.research_reports.competition_artifact import SavedCompetition
from game_market_intel.research_reports.competition_plan import (
    CompetitionPlan,
    PlannedHistory,
)
from game_market_intel.research_reports.competition_receipt import CompetitionReceipt
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.strategy_figures import SavedStrategy
from game_market_intel.research_reports.strategy_receipt import StrategyReceipt
from game_market_intel.research_reports.strategy_versions import (
    model_plan,
    original_bundle,
    parse_plan,
    parse_receipt,
    parse_saved,
)
from game_market_intel.storage.report_extension_snapshot import StoredStrategyPayload

if TYPE_CHECKING:
    from test_competition_bundle import saved as competition_fixture
    from test_strategy_core import NOW
    from test_strategy_core import saved as strategy_fixture
    from test_strategy_provider import plan as model_fixture
else:
    from tests.unit.test_competition_bundle import saved as competition_fixture
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_core import saved as strategy_fixture
    from tests.unit.test_strategy_provider import plan as model_fixture


@pytest.fixture(scope="module")
def competition() -> tuple[SavedCompetition, CompetitionReceipt]:
    saved, _ = competition_fixture()
    bundle = saved.artifact.bundle
    assert bundle.discovery is not None
    plan = CompetitionPlan(
        model_plan=model_fixture(),
        collection_authorization_reference="original-snapshot-unit-fixture",
        source_charge="explicitly-included-no-incremental-charge",
        profiles=(bundle.discovery.use, *(row.use for row in bundle.profiles)),
        histories=tuple(
            PlannedHistory(request=row.snapshot.request, use=row.snapshot.use)
            for row in bundle.histories
        ),
    )
    # Synthetic completed transport observations, not production collection proof.
    observation = CollectionObservation(
        status_code=200, received_bytes=0, body_complete=True, elapsed_ms=1
    )
    receipt = CompetitionReceipt(
        run_id=UUID(hex=saved.artifact.analysis_id.removeprefix("strategy-")),
        owner_user_id=plan.model_plan.owner_user_id,
        report_id=bundle.base.scope.subjects[0].original_report_id,
        binding_sha256="a" * 64,
        plan=plan,
        state="completed",
        synthesis_state="settled",
        review_state="settled",
        synthesis_reserved=plan.model_plan.cost.reserve("extraction"),
        review_reserved=plan.model_plan.cost.reserve("synthesis"),
        synthesis_spent=0,
        review_spent=0,
        slot_released=True,
        created_at=NOW,
        updated_at=NOW,
        artifact_sha256=hashlib.sha256(saved.model_dump_json().encode()).hexdigest(),
        collection_receipts=tuple(
            CollectionReceipt(call=call)
            .advance("dispatched")
            .advance("returned", observation=observation)
            .advance("settled")
            for call in plan.calls
        ),
    )
    return saved, receipt


def strategy_receipt(
    saved: SavedStrategy, source: CompetitionReceipt
) -> StrategyReceipt:
    data = source.model_dump(mode="json", exclude={"collection_receipts"})
    data.update(
        plan=source.plan.model_plan.model_dump(mode="json"),
        report_id=saved.artifact.bundle.scope.subjects[0].original_report_id,
        run_id=saved.artifact.analysis_id.removeprefix("strategy-"),
        artifact_sha256=hashlib.sha256(saved.model_dump_json().encode()).hexdigest(),
    )
    return StrategyReceipt.model_validate_json(json.dumps(data))


def test_supported_original_versions_preserve_complete_artifacts(
    competition: tuple[SavedCompetition, CompetitionReceipt],
) -> None:
    saved, receipt = competition
    legacy, _ = strategy_fixture()
    for artifact, recorded in (
        (saved, receipt),
        (legacy, strategy_receipt(legacy, receipt)),
    ):
        payload = artifact.model_dump_json().encode()
        assert parse_saved(payload) == artifact
        assert parse_receipt(recorded.model_dump(mode="json")) == recorded
        assert parse_plan(recorded.plan.model_dump(mode="json")) == recorded.plan
        assert model_plan(recorded.plan) == model_fixture()
        captured = StoredStrategyPayload.capture(payload)
        assert captured.validate(recorded.report_id, recorded) == artifact
        assert captured.payload == payload
        assert captured.reports == tuple(
            row.original_report_id for row in original_bundle(artifact).scope.subjects
        )
        assert "payload" not in repr(captured)
    assert saved.history_figures and saved.artifact.bundle.profiles
    # External profile IDs are not owner report lookups.
    captured = StoredStrategyPayload.capture(saved.model_dump_json().encode())
    assert len(captured.reports) == 1


@pytest.mark.parametrize("version", [None, "future-version", ""])
@pytest.mark.parametrize("reader", ["plan", "receipt", "saved", "capture"])
def test_missing_or_unknown_version_is_not_a_legacy_default(
    competition: tuple[SavedCompetition, CompetitionReceipt],
    version: str | None,
    reader: str,
) -> None:
    saved, receipt = competition
    if reader == "plan":
        data = receipt.plan.model_dump(mode="json")
        selected, field = data, "version"
    elif reader == "receipt":
        data = receipt.model_dump(mode="json")
        selected, field = data["plan"], "version"
    else:
        data = saved.model_dump(mode="json")
        selected, field = data, "schema_version"
    if version is None:
        selected.pop(field)
    else:
        selected[field] = version
    with pytest.raises((ValueError, ResearchCostUnavailable)):
        if reader == "plan":
            parse_plan(data)
        elif reader == "receipt":
            parse_receipt(data)
        elif reader == "saved":
            parse_saved(json.dumps(data).encode())
        else:
            StoredStrategyPayload.capture(json.dumps(data).encode())


@pytest.mark.parametrize("target", ["strategy", "competition"])
def test_receipt_version_cannot_authorize_another_artifact_version(
    competition: tuple[SavedCompetition, CompetitionReceipt], target: str
) -> None:
    saved, receipt = competition
    legacy, _ = strategy_fixture()
    if target == "competition":
        data = receipt.model_dump(mode="json", exclude={"collection_receipts"})
        data["plan"] = receipt.plan.model_plan.model_dump(mode="json")
        mismatched = StrategyReceipt.model_validate_json(json.dumps(data))
        with pytest.raises(ResearchCostUnavailable):
            StoredStrategyPayload.capture(saved.model_dump_json().encode()).validate(
                receipt.report_id, mismatched
            )
    else:
        data = receipt.model_dump(mode="json")
        data.update(
            strategy_receipt(legacy, receipt).model_dump(mode="json", exclude={"plan"})
        )
        competing = CompetitionReceipt.model_validate_json(json.dumps(data))
        with pytest.raises(ResearchCostUnavailable):
            StoredStrategyPayload.capture(legacy.model_dump_json().encode()).validate(
                competing.report_id, competing
            )


@pytest.mark.parametrize("changed", ["run", "reports", "bytes", "report"])
def test_competition_lookup_and_exact_payload_remain_bound(
    competition: tuple[SavedCompetition, CompetitionReceipt], changed: str
) -> None:
    saved, receipt = competition
    captured = StoredStrategyPayload.capture(saved.model_dump_json().encode())
    report = receipt.report_id
    if changed == "run":
        captured = replace(captured, selected=UUID(int=999))
    elif changed == "reports":
        captured = replace(captured, reports=("report-ffffffffffff",))
    elif changed == "bytes":
        captured = replace(captured, payload=captured.payload + b" ")
    else:
        report = "report-ffffffffffff"
    with pytest.raises(ResearchCostUnavailable):
        captured.validate(report, receipt)


def test_capture_defers_expensive_validation_and_rejects_tampered_history(
    competition: tuple[SavedCompetition, CompetitionReceipt],
) -> None:
    saved, receipt = competition
    data: dict[str, Any] = saved.model_dump(mode="json")
    data["history_figures"] = []
    payload = json.dumps(data).encode()
    # Capture only selects bounded owner report keys while a transaction is open.
    with patch(
        "game_market_intel.storage.report_extension_snapshot.parse_saved",
        side_effect=AssertionError("full validation entered the capture transaction"),
    ):
        captured = StoredStrategyPayload.capture(payload)
    changed = receipt.model_dump(mode="json")
    changed["artifact_sha256"] = hashlib.sha256(payload).hexdigest()
    recorded = CompetitionReceipt.model_validate_json(json.dumps(changed))
    with pytest.raises(ValueError, match="fingerprint mismatch"):
        captured.validate(receipt.report_id, recorded)
