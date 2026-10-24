"""C creation and immutable outcome binding; synthetic records, no SQL/providers."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timedelta
from typing import TYPE_CHECKING, Literal
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import ProductExecutionBinding
from game_market_intel.research_reports.automatic_collection_plan import (
    append_candidate_receipts,
)
from game_market_intel.research_reports.automatic_news_plan import (
    bind_automatic_news,
    verify_unplanned_news_absence,
)
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    ModelRequestBinding,
)
from game_market_intel.research_reports.news_agents import generate_news_events
from game_market_intel.research_reports.news_collection_completion import (
    verify_news_absence,
)
from game_market_intel.research_reports.news_evidence import (
    NewsExcerptUse,
    RetainedNewsExcerpt,
)
from game_market_intel.research_reports.saved_news import (
    AbsentSavedNews,
    NewsJournalSeal,
    NewsModelCompletion,
    NewsSaveEvidence,
    ReviewedSavedNews,
    SavedNewsOutcome,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from tools.verification.strategy_fixtures import originals

if TYPE_CHECKING:
    from test_automatic_news_binding import READY, initial, saved
    from test_automatic_news_planning import news_policy, usage
    from test_automatic_research_planning import compile, context, target
    from test_news_agents import Client, outputs
    from test_news_collection_completion import FINISHED, observed, snapshot
    from test_news_competitor_binding import prepared
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_news_binding import READY, initial, saved
    from tests.unit.test_automatic_news_planning import news_policy, usage
    from tests.unit.test_automatic_research_planning import compile, context, target
    from tests.unit.test_news_agents import Client, outputs
    from tests.unit.test_news_collection_completion import FINISHED, observed, snapshot
    from tests.unit.test_news_competitor_binding import prepared
    from tests.unit.test_strategy_core import NOW


@dataclass(frozen=True)
class Fixture:
    canonical: bytes
    value: SavedNewsOutcome
    evidence: NewsSaveEvidence

    def seal(self) -> NewsJournalSeal:
        return self.value.validate_creation(self.canonical, self.evidence)


def fixture(
    kind: Literal["reviewed", "empty", "identity"] = "reviewed",
    *,
    ongoing: bool = True,
    successor: bool = True,
    source_failure: bool = False,
) -> Fixture:
    selected = news_policy(
        ongoing=ongoing,
        version="uniform-research-policy-v7"
        if successor
        else "uniform-research-policy-v4",
    )
    parent = compile(selected, game=1)
    canonical = originals(
        NOW, steam_identity=kind != "identity", prices=kind != "identity"
    )[1]
    supplied = None
    if source_failure:
        parent, canonical, supplied = prepared(
            ongoing=ongoing, maximum=2, version=7 if successor else 4
        )
    before = saved(parent, canonical)
    rows, discovery = initial(parent, canonical)
    target_binding = target(parent, canonical)
    candidate, expanded = append_candidate_receipts(
        parent, context(), parent.policy, target_binding, rows, discovery, now=READY
    )
    initial_ids = {row.call.call_id for row in rows}
    candidates = (
        tuple(
            row
            if row.call.call_id in initial_ids
            else CollectionReceipt(call=row.call, state="released")
            for row in expanded
        )
        if candidate.plan
        and any(row.call.call_id not in initial_ids for row in expanded)
        else None
    )
    identities = supplied["competitor_identities"] if supplied else ()
    if supplied is not None:
        candidates = supplied["candidate_receipts"]
    binding = bind_automatic_news(
        parent,
        context(),
        parent.policy,
        before,
        canonical,
        rows,
        discovery,
        now=READY,
        candidate_receipts=candidates,
        competitor_identities=identities,
    )
    plan = binding.plan
    projections = (
        tuple(
            snapshot(source, feed="synthetic-news-feed" if kind == "reviewed" else None)
            for index, source in enumerate(plan.sources)
            if not source_failure or index > 0
        )
        if plan is not None
        else ()
    )
    projected = iter(projections)
    collection_rows = []
    for index, source in enumerate(plan.sources if plan else ()):
        if source_failure and index == 0:
            receipt = (
                observed(source, status=503)
                .advance("settled", FINISHED)
                .fail("news_upstream", FINISHED)
            )
        else:
            projection = next(projected)
            receipt = (
                observed(source, size=projection.response_bytes)
                .advance("settled", FINISHED)
                .project(source, projection, FINISHED)
            )
        collection_rows.append(receipt)
    collection = tuple(collection_rows)
    completed = FINISHED + timedelta(seconds=2)
    completion: NewsModelCompletion | None = None
    outcome: ReviewedSavedNews | AbsentSavedNews
    if kind == "reviewed":
        assert plan is not None and len(projections) == 1
        projection = projections[0]
        source = next(row for row in plan.sources if row.request == projection.request)
        item = projection.items[0]
        use = NewsExcerptUse(
            owner_user_id=str(parent.owner_user_id),
            product_request_id=str(parent.attempt_id),
            request_sha256=fingerprint(projection.request.model_dump(mode="json")),
            item_sha256=fingerprint(item.model_dump(mode="json")),
            gid=item.gid,
            authorization_reference=source.permission.authorization_reference,
            storage=True,
            model_text=True,
            display=True,
            export=True,
            synthetic=True,
            custody="report_manual_deletion"
            if source.permission.retention_until is None
            else "external_deadline",
            retention_until=source.permission.retention_until,
        )
        records = (
            RetainedNewsExcerpt(
                request=projection.request,
                item=item,
                use=use,
                retrieved_at=projection.retrieved_at,
                response_sha256=projection.response_sha256,
                response_bytes=projection.response_bytes,
            ),
        )
        model = plan.model_binding(UUID(int=900), records, now=FINISHED)
        artifact = generate_news_events(
            records,
            owner_user_id=str(parent.owner_user_id),
            product_request_id=str(parent.attempt_id),
            synthetic=True,
            analysis_id=model.operation_id,
            client=Client(outputs(records)),
            model=model.cost.model,
            clock=lambda: completed,
            check=lambda: None,
        )
        after = before
        observations = []
        for stage in ("extraction", "synthesis"):
            assert stage == "extraction" or stage == "synthesis"
            request = ModelRequestBinding(
                operation_id=model.operation_id,
                stage=stage,
                model=model.cost.model,
                request_sha256=("c" if stage == "extraction" else "d") * 64,
            )
            execution = ProductExecutionBinding(kind="news", request=request)
            claimed_at = FINISHED if stage == "extraction" else completed
            after = after.claim_bound(execution, claimed_at).settle_bound(
                "news", model.operation_id, stage, 1, completed
            )
            observations.append(
                ModelExecutionObservation(
                    binding=request,
                    response_id="resp_synthetic_" + stage,
                    status="completed",
                    response_sha256=("e" if stage == "extraction" else "f") * 64,
                )
            )
        completion = NewsModelCompletion(
            binding=model,
            observations=(observations[0], observations[1]),
            artifact_sha256=fingerprint(artifact.model_dump(mode="json")),
            spent_usd_nano=(1, 1),
            completed_at=completed,
        )
        outcome = ReviewedSavedNews(model=model, artifact=artifact)
    else:
        proof = (
            verify_news_absence(parent, plan, before, collection, now=completed)
            if plan is not None
            else verify_unplanned_news_absence(parent, binding, before, now=completed)
        )
        after = before.accept_news_absence(proof)
        outcome = AbsentSavedNews(proof=proof)
    assert before.original is not None
    value = SavedNewsOutcome(
        owner_user_id=parent.owner_user_id,
        attempt_id=parent.attempt_id,
        request_sha256=parent.request_sha256,
        original=before.original,
        binding=binding,
        collection=collection,
        completed_at=completed,
        outcome=outcome,
    )
    evidence = NewsSaveEvidence(
        execution=parent,
        context=context(),
        before=before,
        after=after,
        target_receipts=rows,
        discovery=discovery,
        candidate_receipts=candidates,
        competitor_identities=identities,
        collection=collection,
        projections=projections,
        model_completion=completion,
    )
    return Fixture(canonical, value, evidence)


@pytest.mark.parametrize("kind", ["reviewed", "empty", "identity"])
@pytest.mark.parametrize("successor", [False, True])
def test_exact_outcomes_roundtrip_without_changing_original_or_counting_success(
    kind: Literal["reviewed", "empty", "identity"],
    successor: bool,
) -> None:
    case = fixture(kind, successor=successor)
    assert case.evidence.execution.version == (
        "automatic-research-plan-v5" if successor else "automatic-research-plan-v2"
    )
    canonical = case.canonical
    before = case.evidence.before.model_dump_json()
    result = case.seal()
    assert result.outcome_sha256 == case.value.sha256
    assert result.original == case.value.original
    assert SavedNewsOutcome.model_validate_json(case.value.to_bytes()) == case.value
    assert case.canonical == canonical
    assert case.evidence.before.model_dump_json() == before
    assert usage(case.evidence.after).paid_attempts == 1
    assert usage(case.evidence.after).successful_reports == 0
    if kind != "reviewed":
        assert case.evidence.model_completion is None
        assert all(row.actual_units is None for row in case.evidence.after.stages[2:4])


def test_paid_pair_without_exact_output_seal_is_not_readable_completion() -> None:
    case = fixture()
    assert all(row.state == "settled" for row in case.evidence.after.stages[2:4])
    with pytest.raises(ValueError, match="sealed readable"):
        case.value.validate_creation(
            case.canonical, replace(case.evidence, model_completion=None)
        )
    assert case.evidence.model_completion
    wrong = case.evidence.model_completion.model_copy(
        update={"artifact_sha256": "1" * 64}
    )
    with pytest.raises(ValueError, match="sealed readable"):
        case.value.validate_creation(
            case.canonical, replace(case.evidence, model_completion=wrong)
        )


def test_complete_projection_and_automatic_binding_are_mandatory() -> None:
    case = fixture("empty")
    with pytest.raises(ValueError, match="complete projection"):
        case.value.validate_creation(
            case.canonical, replace(case.evidence, projections=())
        )
    with pytest.raises(ValueError):
        case.value.validate_creation(
            case.canonical, replace(case.evidence, target_receipts=())
        )
    with pytest.raises(ValueError, match="ownership"):
        case.value.validate_creation(
            case.canonical, replace(case.evidence, collection=())
        )
    changed = case.value.binding.model_copy(update={"target_receipts_sha256": "1" * 64})
    with pytest.raises(ValueError, match="automatic derivation"):
        case.value.model_copy(update={"binding": changed}).validate_creation(
            case.canonical, case.evidence
        )


def test_changed_original_request_owner_or_model_role_cannot_pass() -> None:
    case = fixture()
    with pytest.raises(ValueError):
        case.value.validate_creation(case.canonical + b" ", case.evidence)
    with pytest.raises(ValueError, match="ownership"):
        case.value.validate_creation(
            case.canonical, replace(case.evidence, context=context(2))
        )
    assert isinstance(case.value.outcome, ReviewedSavedNews)
    model = case.value.outcome.model.model_copy(update={"operation_id": UUID(int=901)})
    changed = case.value.outcome.model_copy(update={"model": model})
    with pytest.raises(ValueError, match="model binding"):
        case.value.model_copy(update={"outcome": changed}).validate_creation(
            case.canonical, case.evidence
        )


def test_unknown_model_response_and_already_attempted_absence_fail_closed() -> None:
    reviewed = fixture()
    completion = reviewed.evidence.model_completion
    assert completion is not None
    bad = completion.observations[1].model_copy(update={"status": "incomplete"})
    with pytest.raises(ValueError, match="completed pair"):
        NewsModelCompletion.model_validate(
            {
                **completion.model_dump(),
                "observations": (completion.observations[0], bad),
            }
        )
    empty = fixture("empty")
    with pytest.raises(ValueError):
        empty.value.validate_creation(
            empty.canonical, replace(empty.evidence, before=reviewed.evidence.after)
        )


def test_branches_are_mutually_exclusive_and_missing_fields_never_become_zero() -> None:
    case = fixture("empty")
    data = case.value.model_dump()
    data["outcome"]["artifact"] = fixture().value.outcome.model_dump()
    with pytest.raises(ValueError):
        SavedNewsOutcome.model_validate(data)
    receipt = case.value.collection[0].model_dump()
    del receipt["outcome"]["permitted_items"]
    with pytest.raises(ValueError):
        type(case.value.collection[0]).model_validate(receipt)


def test_forged_empty_projection_count_does_not_hide_evidence() -> None:
    reviewed = fixture()
    empty = fixture("empty")
    # An absence row may be syntactically valid, but the exact actual response
    # projection is still required at creation; hashes/counts cannot be invented.
    with pytest.raises(ValueError, match="complete projection"):
        empty.value.validate_creation(
            empty.canonical,
            replace(empty.evidence, projections=reviewed.evidence.projections),
        )


def test_fee_record_mismatch_cannot_be_hidden_by_a_valid_settled_charge() -> None:
    case = fixture()
    after = case.evidence.after
    stages = tuple(
        row.changed(actual_units=2) if row.stage == "news_review" else row
        for row in after.stages
    )
    changed = after.model_validate({**after.model_dump(), "stages": stages})
    assert changed.stages[3].actual_units == 2
    assert changed.stages[3].actual_units < changed.stages[3].reserved_units
    with pytest.raises(ValueError, match="dispatch and settlement"):
        case.value.validate_creation(
            case.canonical, replace(case.evidence, after=changed)
        )
    completion = case.evidence.model_completion
    assert completion is not None
    with pytest.raises(ValueError):
        NewsModelCompletion.model_validate(
            {**completion.model_dump(), "spent_usd_nano": (1, None)}
        )
