"""Saved C reopening preserves source loss without recollection or fee mutation."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Literal
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import ProductExecutionBinding
from game_market_intel.research_reports.automatic_collection_plan import (
    bind_discovered_candidates,
    bind_target_collection,
)
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_receipt import StrategyReceipt
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
    SemanticArtifact,
    semantic_histories,
)
from game_market_intel.services.owned_strategy import OwnedStrategyService
from game_market_intel.storage.competition_snapshot import StoredCompetitionSnapshot
from game_market_intel.storage.news_strategy_snapshot import StoredNewsStrategySnapshot
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository
from game_market_intel.storage.report_extension_snapshot import StoredStrategyPayload

if TYPE_CHECKING:
    from test_automatic_news_planning import news_policy
    from test_news_competitor_binding import prepared
    from test_report_extension_snapshot import unit
    from test_saved_news import Fixture, fixture
    from test_strategy_news_bundle import capture
    from test_strategy_news_generation import generate
else:
    from tests.unit.test_automatic_news_planning import news_policy
    from tests.unit.test_news_competitor_binding import prepared
    from tests.unit.test_report_extension_snapshot import unit
    from tests.unit.test_saved_news import Fixture, fixture
    from tests.unit.test_strategy_news_bundle import capture
    from tests.unit.test_strategy_news_generation import generate


def saved_case(
    kind: Literal["reviewed", "empty", "identity"] = "reviewed",
    *,
    source_failure: bool = False,
    invalid_news: bool = False,
    ongoing: bool = True,
) -> tuple[Fixture, StoredNewsStrategySnapshot, StrategyReceipt, SavedSemanticResearch]:
    def closed_collection(**kwargs: Any) -> Any:
        parent, raw, inputs = prepared(**kwargs)
        # This read case models a finished B collection with unavailable history.
        # Seal the released entry before constructing the C outcome, never after.
        inputs = dict(inputs)
        inputs["candidate_receipts"] = tuple(
            row.advance("released") if row.state == "reserved" else row
            for row in inputs["candidate_receipts"]
        )
        return parent, raw, inputs

    def selected_policy(**changes: Any) -> Any:
        selected = news_policy(**changes)
        if source_failure:
            return selected
        data = selected.model_dump()
        data.update(
            profile_permission=None,
            history_permission=None,
            maximum_comparisons=0,
            source_charge=None,
        )
        data["news"]["maximum_subjects"] = 1
        return type(selected).model_validate(data)

    with (
        patch("tests.unit.test_saved_news.prepared", side_effect=closed_collection),
        patch("tests.unit.test_saved_news.news_policy", side_effect=selected_policy),
    ):
        case = fixture(kind, source_failure=source_failure, ongoing=ongoing)
    saved, responses = generate(case, invalid_news=invalid_news)
    assert len(responses.inputs) == 2
    model = case.evidence.execution.model_plan
    now = case.value.completed_at
    run = UUID(hex=saved.artifact.analysis_id.removeprefix("strategy-"))
    payload = saved.model_dump_json().encode("utf-8")
    receipt = StrategyReceipt(
        run_id=run,
        owner_user_id=case.value.owner_user_id,
        report_id=case.value.original.report_id,
        binding_sha256=case.value.binding.collection_binding_sha256,
        plan=model,
        state="completed",
        synthesis_state="settled",
        review_state="settled",
        synthesis_reserved=model.cost.reserve("extraction"),
        review_reserved=model.cost.reserve("synthesis"),
        synthesis_spent=1,
        review_spent=1,
        slot_released=True,
        created_at=now,
        updated_at=now,
        artifact_sha256=hashlib.sha256(payload).hexdigest(),
    )
    attempt = case.evidence.after
    for role in ("extraction", "synthesis"):
        assert role == "extraction" or role == "synthesis"
        execution = ProductExecutionBinding(
            kind="strategy",
            request=ModelRequestBinding(
                operation_id=run,
                stage=role,
                model=model.cost.model,
                request_sha256=("8" if role == "extraction" else "9") * 64,
            ),
        )
        attempt = attempt.claim_bound(execution, now).settle_bound(
            "strategy", run, role, 1, now
        )
    news = replace(capture(case), attempt=attempt)
    artifact = StoredStrategyPayload.capture(payload)
    collection = None
    assert isinstance(saved.artifact.bundle, NewsStrategyBundle)
    base = saved.artifact.bundle.base
    if isinstance(base, CompetitionBundle):
        parent = case.evidence.execution
        target = bind_target_collection(
            parent,
            case.value.context,
            parent.policy,
            report_id=case.value.original.report_id,
            original_sha256=case.value.original.content_sha256,
            original_bytes=case.canonical,
            now=parent.created_at,
        )
        binding = bind_discovered_candidates(
            parent,
            case.value.context,
            parent.policy,
            target,
            case.evidence.discovery,
            now=case.value.binding.created_at,
        )
        assert binding.plan is not None
        source = CompetitionCollectionRun(
            run_id=run,
            owner_user_id=parent.owner_user_id,
            report_id=receipt.report_id,
            binding_sha256=binding.sha256,
            plan=binding.plan,
            state="collected",
            collection_receipts=case.evidence.candidate_receipts
            or case.evidence.target_receipts,
            created_at=parent.created_at,
            updated_at=base.collected_at,
            deadline_at=base.collected_at,
            closed_at=base.collected_at,
            bundle_sha256=base.sha256,
        )
        collection = StoredCompetitionSnapshot(
            artifact,
            json.dumps(
                base.model_dump(mode="json"),
                ensure_ascii=False,
                allow_nan=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8"),
            source,
            case.value.context,
        )
    execution_payload = None
    if collection is None:
        parent = case.evidence.execution
        target = bind_target_collection(
            parent,
            case.value.context,
            parent.policy,
            report_id=case.value.original.report_id,
            original_sha256=case.value.original.content_sha256,
            original_bytes=case.canonical,
            now=case.value.binding.created_at,
        )
        assert target.plan is None
        receipt = receipt.model_copy(update={"binding_sha256": target.sha256})
        execution_payload = parent.model_dump_json().encode("utf-8")
    snapshot = StoredNewsStrategySnapshot(artifact, news, collection, execution_payload)
    return case, snapshot, receipt, saved


@pytest.mark.parametrize("kind", ["reviewed", "empty", "identity"])
@pytest.mark.parametrize("invalid_news", [False, True])
def test_owned_read_preserves_valid_results_and_exclusions_after_expiry(
    kind: Literal["reviewed", "empty", "identity"], invalid_news: bool
) -> None:
    case, snapshot, receipt, saved = saved_case(kind, invalid_news=invalid_news)
    before = snapshot.news.attempt.model_dump_json(), snapshot.news.payload
    uow = unit(case.canonical)
    uow.strategy.command.return_value = receipt
    uow.strategy.read_product_snapshot.return_value = (snapshot, receipt)
    factory = MagicMock(return_value=uow)
    result = OwnedStrategyService(
        factory, clock=lambda: case.value.completed_at + timedelta(days=365)
    ).read(case.value.owner_user_id, receipt.report_id)
    assert result.saved == saved
    assert saved.artifact.partial is (kind == "reviewed" and invalid_news)
    assert before == (snapshot.news.attempt.model_dump_json(), snapshot.news.payload)
    assert snapshot.news.attempt.result is None
    uow.commit.assert_not_called()
    uow.daily_products.complete.assert_not_called()
    uow.news_outcomes.publish.assert_not_called()


def test_b_and_surviving_news_keep_both_independent_journals() -> None:
    case, snapshot, receipt, saved = saved_case(source_failure=True)
    assert snapshot.competition is not None
    assert (
        snapshot.validate(
            receipt.report_id,
            receipt,
            canonical=case.canonical,
            now=case.value.completed_at,
        )
        == saved
    )
    for changed in (
        replace(snapshot, competition=None),
        replace(
            snapshot,
            competition=replace(
                snapshot.competition,
                collection_payload=snapshot.competition.collection_payload + b" ",
            ),
        ),
    ):
        with pytest.raises((ValueError, ResearchCostUnavailable)):
            changed.validate(
                receipt.report_id,
                receipt,
                canonical=case.canonical,
                now=case.value.completed_at,
            )


@pytest.mark.parametrize(
    "fault",
    [
        "payload",
        "seal",
        "owner",
        "attempt",
        "request",
        "execution",
        "fee",
        "binding",
        "run",
        "original",
    ],
)
def test_changed_custody_or_accounting_cannot_release_saved_c(fault: str) -> None:
    case, snapshot, receipt, _ = saved_case()
    news = snapshot.news
    canonical = case.canonical
    if fault == "payload":
        news = replace(news, payload=news.payload + b" ")
    elif fault == "seal":
        news = replace(
            news, seal=news.seal.model_copy(update={"outcome_sha256": "f" * 64})
        )
    elif fault in {"owner", "attempt", "request"}:
        updates: dict[str, Any] = {
            {
                "owner": "owner_user_id",
                "attempt": "attempt_id",
                "request": "request_sha256",
            }[fault]: "f" * 64 if fault == "request" else UUID(int=999),
        }
        news = replace(news, attempt=news.attempt.model_copy(update=updates))
    elif fault in {"execution", "fee"}:
        rows = list(news.attempt.stages)
        rows[4] = rows[4].model_copy(
            update={"execution": None} if fault == "execution" else {"actual_units": 0}
        )
        news = replace(
            news, attempt=news.attempt.model_copy(update={"stages": tuple(rows)})
        )
    elif fault == "run":
        receipt = receipt.model_copy(update={"run_id": UUID(int=999)})
    elif fault == "binding":
        receipt = receipt.model_copy(update={"binding_sha256": "f" * 64})
    else:
        canonical += b" "
    changed = replace(snapshot, news=news)
    with pytest.raises((ValueError, ResearchCostUnavailable)):
        changed.validate(
            receipt.report_id, receipt, canonical=canonical, now=case.value.completed_at
        )


@pytest.mark.parametrize("source_failure", [False, True])
def test_saved_c_uses_model_phase_clock_without_expiring_read_custody(
    source_failure: bool,
) -> None:
    case, snapshot, receipt, saved = saved_case(source_failure=source_failure)
    base_deadline = (
        snapshot.competition.collection.created_at
        + timedelta(seconds=snapshot.competition.collection.plan.deadline_seconds)
        if snapshot.competition is not None
        else receipt.created_at
    )
    began = base_deadline + timedelta(seconds=1)
    completed = began + timedelta(seconds=1)
    document = saved.model_dump(mode="python")
    document["artifact"]["generated_at"] = completed
    analysis = SemanticArtifact.model_validate(document["artifact"])
    document["analysis_sha256"] = fingerprint(analysis.model_dump(mode="json"))
    document["history_figures"] = semantic_histories(analysis)
    later = SavedSemanticResearch.model_validate(document)
    payload = later.model_dump_json().encode("utf-8")
    artifact = StoredStrategyPayload.capture(payload)
    model = receipt.model_copy(
        update={
            "created_at": began,
            "updated_at": completed,
            "artifact_sha256": hashlib.sha256(payload).hexdigest(),
        }
    )
    rows = tuple(
        row.model_copy(
            update={
                "claimed_at": began,
                "dispatched_at": began,
                "settled_at": completed,
            }
        )
        if row.stage in {"strategic_synthesis", "strategic_review"}
        else row
        for row in snapshot.news.attempt.stages
    )
    attempt = snapshot.news.attempt.model_copy(update={"stages": rows})
    snapshot = replace(
        snapshot,
        artifact=artifact,
        news=replace(snapshot.news, attempt=attempt),
        competition=replace(snapshot.competition, artifact=artifact)
        if snapshot.competition is not None
        else None,
    )
    assert completed < attempt.expires_at
    assert (
        snapshot.validate(
            model.report_id,
            model,
            canonical=case.canonical,
            now=completed + timedelta(days=30),
        )
        == later
    )
    # A historical source deadline is not the C model deadline; neither the
    # model's actual budget nor the product's execution deadline is extended.
    for expired in (
        began + timedelta(seconds=model.plan.deadline_seconds),
        attempt.expires_at,
    ):
        with pytest.raises(ResearchCostUnavailable):
            snapshot.validate(
                model.report_id,
                model.model_copy(update={"updated_at": expired}),
                canonical=case.canonical,
                now=expired + timedelta(days=30),
            )


def test_embedded_news_and_expired_custody_cannot_authorize_read() -> None:
    case, snapshot, receipt, _ = saved_case(ongoing=False)
    with pytest.raises(ResearchCostUnavailable):
        snapshot.artifact.validate(receipt.report_id, receipt)
    with pytest.raises(ValueError):
        snapshot.validate(
            receipt.report_id,
            receipt,
            canonical=case.canonical,
            now=case.value.completed_at + timedelta(days=365),
        )


@pytest.mark.parametrize("kind", ["reviewed", "empty"])
@pytest.mark.parametrize(
    "fault", ["missing_plan", "foreign_plan", "candidate_as_model"]
)
def test_original_binding_and_candidate_boundary_remain_distinct(
    kind: Literal["reviewed", "empty"], fault: str
) -> None:
    case, snapshot, receipt, saved = saved_case(kind)
    assert snapshot.competition is None
    assert receipt.binding_sha256 != case.value.binding.collection_binding_sha256
    assert (
        snapshot.validate(
            receipt.report_id,
            receipt,
            canonical=case.canonical,
            now=case.value.completed_at,
        )
        == saved
    )
    if fault == "missing_plan":
        snapshot = replace(snapshot, execution_payload=None)
    elif fault == "foreign_plan":
        assert snapshot.execution_payload is not None
        document = json.loads(snapshot.execution_payload)
        document["request_sha256"] = "f" * 64
        snapshot = replace(
            snapshot, execution_payload=json.dumps(document).encode("utf-8")
        )
    else:
        receipt = receipt.model_copy(
            update={"binding_sha256": case.value.binding.collection_binding_sha256}
        )
    with pytest.raises((ValueError, ResearchCostUnavailable)):
        snapshot.validate(
            receipt.report_id,
            receipt,
            canonical=case.canonical,
            now=case.value.completed_at,
        )


def test_repository_captures_news_once_without_parsing_or_writing() -> None:
    case, snapshot, receipt, _ = saved_case()
    session = MagicMock()
    repository = PostgresqlStrategyRepository(
        session, receipt.owner_user_id, lambda: None
    )
    with (
        patch.object(
            repository, "read_snapshot", return_value=(snapshot.artifact, receipt)
        ),
        patch(
            "game_market_intel.storage.postgresql.strategy.PostgresqlNewsOutcomeRepository"
        ) as news,
        patch.object(
            StoredNewsStrategySnapshot, "validate", side_effect=AssertionError
        ),
        patch.object(
            repository,
            "read_automatic_plan_bytes",
            return_value=snapshot.execution_payload,
        ) as plan,
    ):
        news.return_value.read.return_value = snapshot.news
        assert repository.read_product_snapshot(receipt.report_id) == (
            snapshot,
            receipt,
        )
        lookup = snapshot.artifact.news
        assert lookup is not None
        news.return_value.read.assert_called_once_with(
            case.value.context, receipt.report_id, lookup.run_id
        )
        plan.assert_called_once_with(case.value.context)
    session.commit.assert_not_called()
    session.execute.assert_not_called()


@pytest.mark.parametrize("field", ["owner_user_id", "attempt_id", "request_sha256"])
@pytest.mark.parametrize("invalid", [None, 1, {}, []])
def test_invalid_lookup_is_rejected_before_storage_queries(
    field: str, invalid: object
) -> None:
    _, snapshot, _, _ = saved_case()
    value = json.loads(snapshot.artifact.payload)
    value["artifact"]["bundle"]["news"][field] = invalid
    with pytest.raises((ValueError, ResearchCostUnavailable)):
        StoredStrategyPayload.capture(json.dumps(value).encode("utf-8"))
