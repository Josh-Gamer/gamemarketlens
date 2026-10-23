"""Owned C re-open checks use captured seals, never transient provider inputs."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Literal
from uuid import UUID

import pytest

from game_market_intel.research_reports import news_plan
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    publishable_events,
)
from game_market_intel.research_reports.saved_news import (
    MAX_SAVED_NEWS_BYTES,
    ReviewedSavedNews,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.storage.news_snapshot import StoredNewsSnapshot

if TYPE_CHECKING:
    from test_automatic_news_planning import usage
    from test_saved_news import Fixture, fixture
else:
    from tests.unit.test_automatic_news_planning import usage
    from tests.unit.test_saved_news import Fixture, fixture


def capture(case: Fixture) -> StoredNewsSnapshot:
    value, evidence = case.value, case.evidence
    return StoredNewsSnapshot.capture(
        value.to_bytes(),
        owner=value.owner_user_id,
        report_id=value.original.report_id,
        context=evidence.context,
        seal=case.seal(),
        attempt=evidence.after,
        model_completion=evidence.model_completion,
    )


@pytest.mark.parametrize("kind", ["reviewed", "empty", "identity"])
@pytest.mark.parametrize("successor", [False, True])
def test_reopen_after_execution_expiry_uses_saved_custody_not_projection_prose(
    kind: Literal["reviewed", "empty", "identity"],
    successor: bool,
) -> None:
    case = fixture(kind, successor=successor)
    snapshot = capture(case)
    assert (
        snapshot.validate(
            case.canonical, now=case.evidence.execution.deadline_at + timedelta(days=30)
        )
        == case.value
    )
    assert not hasattr(snapshot, "projections")
    assert "Synthetic update" not in snapshot.seal.model_dump_json()
    assert snapshot == capture(case)


def test_external_retention_is_not_extended_by_sealing_or_reading() -> None:
    case = fixture(ongoing=False)
    snapshot = capture(case)
    assert snapshot.validate(case.canonical, now=case.value.completed_at) == case.value
    with pytest.raises(ValueError, match="retention"):
        snapshot.validate(
            case.canonical, now=case.value.completed_at + timedelta(days=2)
        )


@pytest.mark.parametrize("change", ["owner", "report", "request", "seal", "bytes"])
def test_capture_rejects_foreign_or_modified_exact_lookup(change: str) -> None:
    case = fixture()
    value = case.value
    owner = UUID(int=2) if change == "owner" else value.owner_user_id
    report = "report-000000000099" if change == "report" else value.original.report_id
    context = (
        replace(case.evidence.context, request_sha256="1" * 64)
        if change == "request"
        else case.evidence.context
    )
    seal = (
        case.seal().model_copy(update={"outcome_sha256": "2" * 64})
        if change == "seal"
        else case.seal()
    )
    payload = value.to_bytes() + b" " if change == "bytes" else value.to_bytes()
    with pytest.raises(ValueError, match="lookup key"):
        StoredNewsSnapshot.capture(
            payload,
            owner=owner,
            report_id=report,
            context=context,
            seal=seal,
            attempt=case.evidence.after,
            model_completion=case.evidence.model_completion,
        )


def test_recapture_equality_and_read_validation_detect_journal_or_fee_change() -> None:
    case = fixture()
    snapshot = capture(case)
    seal = snapshot.seal.model_copy(update={"collection_sha256": "1" * 64})
    changed = replace(snapshot, seal=seal)
    assert changed != snapshot
    with pytest.raises(ValueError, match="captured seal"):
        changed.validate(case.canonical, now=case.value.completed_at)
    changed = replace(snapshot, attempt=case.evidence.before)
    assert changed != snapshot
    with pytest.raises(ValueError, match="dispatch and settlement"):
        changed.validate(case.canonical, now=case.value.completed_at)
    with pytest.raises(ValueError, match="captured seal"):
        replace(snapshot, model_completion=None).validate(
            case.canonical, now=case.value.completed_at
        )
    assert snapshot.attempt == case.evidence.after


def test_no_evidence_read_needs_exact_unused_stage_receipt() -> None:
    case = fixture("empty")
    snapshot = capture(case)
    with pytest.raises(ValueError, match="captured ledger"):
        replace(snapshot, attempt=case.evidence.before).validate(
            case.canonical, now=case.value.completed_at
        )


def test_capture_is_bounded_and_does_not_accept_a_legacy_artifact() -> None:
    case = fixture("empty")
    for payload in (b"", b"x" * (MAX_SAVED_NEWS_BYTES + 1), b"[]", case.canonical):
        with pytest.raises(ValueError):
            StoredNewsSnapshot.capture(
                payload,
                owner=case.value.owner_user_id,
                report_id=case.value.original.report_id,
                context=case.evidence.context,
                seal=case.seal(),
                attempt=case.evidence.after,
                model_completion=None,
            )


def test_reopen_does_not_rebind_to_a_later_prompt_revision(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = fixture()
    snapshot = capture(case)
    monkeypatch.setattr(news_plan, "_load_prompt", lambda _: "Future prompt revision.")
    assert snapshot.validate(case.canonical, now=case.value.completed_at) == case.value
    with pytest.raises(ValueError, match="current exact model input"):
        case.seal()


def test_read_rejects_valid_but_inconsistent_c_role_spend() -> None:
    case = fixture()
    snapshot = capture(case)
    after = snapshot.attempt
    stages = tuple(
        row.changed(actual_units=2) if row.stage == "news_research" else row
        for row in after.stages
    )
    changed = after.model_validate({**after.model_dump(), "stages": stages})
    with pytest.raises(ValueError, match="dispatch and settlement"):
        replace(snapshot, attempt=changed).validate(
            case.canonical, now=case.value.completed_at
        )


def test_read_rejects_retargeted_execution_budget_or_bypassed_capture() -> None:
    case = fixture()
    snapshot = capture(case)
    budget = snapshot.attempt.execution_budget
    assert budget is not None
    changed = snapshot.attempt.model_copy(
        update={"execution_budget": budget.model_copy(update={"plan_sha256": "1" * 64})}
    )
    with pytest.raises(ValueError, match="captured seal"):
        replace(snapshot, attempt=changed).validate(
            case.canonical, now=case.value.completed_at
        )
    with pytest.raises(ValueError, match="bytes differ"):
        replace(snapshot, payload=b"x" * (MAX_SAVED_NEWS_BYTES + 1)).validate(
            case.canonical, now=case.value.completed_at
        )


def test_incomplete_review_preserves_exclusions_and_success_count() -> None:
    case = fixture()
    outcome = case.value.outcome
    completion = case.evidence.model_completion
    assert isinstance(outcome, ReviewedSavedNews) and completion is not None
    data = outcome.artifact.model_dump()
    data["review"]["coverage"] = "incomplete"
    data["review"]["omitted_record_sha256"] = (outcome.artifact.records[0].sha256,)
    data["review"]["decisions"][0]["status"] = "reject"
    data["roles"][1]["output_sha256"] = fingerprint(data["review"])
    artifact = NewsEventArtifact.model_validate(data)
    value = case.value.model_copy(
        update={"outcome": ReviewedSavedNews(model=outcome.model, artifact=artifact)}
    )
    evidence = replace(
        case.evidence,
        model_completion=completion.model_copy(
            update={"artifact_sha256": fingerprint(artifact.model_dump(mode="json"))}
        ),
    )
    partial = replace(case, value=value, evidence=evidence)
    snapshot = capture(partial)
    reopened = snapshot.validate(case.canonical, now=value.completed_at)
    assert isinstance(reopened.outcome, ReviewedSavedNews)
    assert reopened.outcome.artifact.review.coverage == "incomplete"
    assert reopened.outcome.artifact.review.decisions[0].status == "reject"
    assert reopened.outcome.artifact.draft.events == outcome.artifact.draft.events
    assert (
        publishable_events(
            reopened.outcome.artifact,
            owner_user_id=str(value.owner_user_id),
            channel="web",
            now=value.completed_at,
            check=lambda: None,
        )
        == ()
    )
    assert snapshot.attempt.result is None
    assert usage(snapshot.attempt).successful_reports == 0
    assert usage(snapshot.attempt).spent_units == usage(case.evidence.after).spent_units
