"""Saved C composition isolates coverage loss; no collection or model dispatch."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Literal
from uuid import UUID

import pytest

from game_market_intel.research_reports.competition_bundle import (
    CompetitionBundle,
    automatic_candidate_decision,
)
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.saved_news import ReviewedSavedNews
from game_market_intel.research_reports.strategy_contract import StrategyBundle
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.research_reports.strategy_news_bundle import (
    NewsStrategyBundle,
    compose_news_strategy,
)
from game_market_intel.storage.news_snapshot import StoredNewsSnapshot
from tools.verification.strategy_fixtures import request_for

if TYPE_CHECKING:
    from test_saved_news import Fixture, fixture
    from test_saved_news_projection import absence_case
    from test_strategy_core import NOW
else:
    from tests.unit.test_saved_news import Fixture, fixture
    from tests.unit.test_saved_news_projection import absence_case
    from tests.unit.test_strategy_core import NOW


def base_for(case: Fixture) -> StrategyBundle | CompetitionBundle:
    base = build_bundle(
        request_for((case.canonical,), NOW),
        {case.value.original.report_id: case.canonical},
        case.evidence.execution.model_plan.source_grants,
        now=case.value.completed_at,
    )
    discovery = case.evidence.discovery
    identities = case.evidence.competitor_identities
    if not identities:
        return base
    assert discovery is not None
    return CompetitionBundle(
        base=base,
        collected_at=case.value.binding.created_at,
        discovery=discovery,
        decisions=tuple(
            automatic_candidate_decision(discovery, item.profile) for item in identities
        ),
        profiles=tuple(item.profile for item in identities),
        histories=(),
    )


def capture(case: Fixture) -> StoredNewsSnapshot:
    return StoredNewsSnapshot.capture(
        case.value.to_bytes(),
        owner=case.value.owner_user_id,
        report_id=case.value.original.report_id,
        context=case.value.context,
        seal=case.seal(),
        attempt=case.evidence.after,
        model_completion=case.evidence.model_completion,
    )


def compose(case: Fixture) -> NewsStrategyBundle:
    return compose_news_strategy(
        base_for(case),
        capture(case),
        case.canonical,
        case.value.context,
        execution_sha256=case.evidence.execution.sha256,
        collection_binding_sha256=case.value.binding.collection_binding_sha256,
        now=case.value.completed_at,
        check=lambda: None,
    )


@pytest.mark.parametrize("source_failure", [False, True])
def test_reviewed_news_preserves_base_and_forwards_only_source_facts(
    source_failure: bool,
) -> None:
    case = fixture(source_failure=source_failure)
    base = base_for(case)
    before = base.model_dump_json(), case.value.to_bytes(), case.evidence.after
    value = compose(case)
    assert NewsStrategyBundle.model_validate_json(value.model_dump_json()) == value
    assert value.base == base and value.news == case.value
    assert value.evidence[: len(base.evidence)] == base.evidence
    assert value.metrics == base.metrics
    assert value.scope.as_of == case.value.completed_at
    assert isinstance(case.value.outcome, ReviewedSavedNews)
    assert len(value.evidence) == len(base.evidence) + len(value.records)
    assert all(
        row.nature == "testimony" for row in value.evidence[len(base.evidence) :]
    )
    calls = []
    payload: Any = value.model_input(
        now=case.value.completed_at, check=lambda: calls.append("checked")
    )
    assert calls == ["checked", "checked", "checked"]
    news: Any = payload["news"]
    assert news["events"]
    assert news["review_coverage"] == "complete_for_retained_input"
    assert news["collection_coverage"] == (
        "limited" if source_failure else "complete_for_planned_requests"
    )
    assert all(not row["independent_fact_confirmation"] for row in news["events"])
    for source in value.records:
        assert isinstance(source, RetainedNewsExcerpt)
        assert any(
            row["statement"] == source.item.excerpt for row in payload["evidence"]
        )
        assert any(
            row["record_sha256"] == source.sha256
            and row["evidence_id"] == source.evidence_id
            and row["published_at"] == source.item.published_at.isoformat()
            for row in news["publication_dates"]
        )
    if source_failure:
        assert news["source_outcomes"][0]["outcome"] == {
            "kind": "ordinary_failure",
            "reason": "news_upstream",
        }
        assert len(value.records) == 1
        assert isinstance(value.records[0], RetainedNewsExcerpt)
        assert value.records[0].request.subject_id != "subject-0"
        assert (
            news["events"][0]["event"]["subject_id"]
            == value.records[0].request.subject_id
        )
    assert (
        base.model_dump_json(),
        case.value.to_bytes(),
        case.evidence.after,
    ) == before


@pytest.mark.parametrize(
    ("kind", "source_failure"), [("empty", False), ("empty", True), ("identity", False)]
)
def test_absent_news_preserves_all_original_evidence_without_inventing_events(
    kind: Literal["empty", "identity"], source_failure: bool
) -> None:
    case = fixture(kind, source_failure=source_failure)
    value = compose(case)
    assert value.records == ()
    assert value.evidence == value.base.evidence
    assert value.metrics == value.base.metrics
    payload: Any = value.model_input(now=case.value.completed_at, check=lambda: None)
    assert payload["evidence"] == value.base.model_input()["evidence"]
    assert payload["news"]["events"] == []
    assert payload["news"]["review_coverage"] == "no_substantive_news"
    assert case.evidence.model_completion is None
    assert all(row.state == "no_evidence" for row in case.evidence.after.stages[2:4])
    assert case.evidence.after.stages[4:] == case.evidence.before.stages[4:]


@pytest.mark.parametrize("reason", ["news_timeout", "source_wait_expired"])
def test_all_news_sources_unavailable_preserve_the_report_input(reason: str) -> None:
    case = fixture("empty", source_failure=True)
    rows = []
    for row in case.value.collection:
        if reason == "news_timeout":
            assert row.observation is not None
            observed = row.observation.model_copy(
                update={"status_code": 504, "body_complete": False}
            )
            row = row.model_copy(update={"observation": observed, "outcome": None})
            rows.append(row.fail("news_timeout", row.updated_at))
        else:
            row = row.model_copy(
                update={
                    "state": "reserved",
                    "observation": None,
                    "spent_usd_nano": None,
                    "outcome": None,
                }
            )
            rows.append(row.release("source_wait_expired", row.updated_at))
    case = absence_case(case, tuple(rows), ())
    value = compose(case)
    payload: Any = value.model_input(now=case.value.completed_at, check=lambda: None)
    assert value.evidence == value.base.evidence and value.evidence
    assert payload["news"]["events"] == []
    assert len(payload["news"]["source_outcomes"]) == 2
    assert all(
        row["outcome"]["reason"] == reason for row in payload["news"]["source_outcomes"]
    )
    assert case.evidence.model_completion is None


@pytest.mark.parametrize(
    "field", ["owner", "context", "payload", "plan", "collection", "root"]
)
def test_composition_requires_exact_saved_custody_and_execution(field: str) -> None:
    case = fixture()
    snapshot = capture(case)
    context = case.value.context
    canonical = case.canonical
    execution_hash = case.evidence.execution.sha256
    binding_hash = case.value.binding.collection_binding_sha256
    if field == "owner":
        snapshot = replace(snapshot, owner=UUID(int=999))
    elif field == "context":
        context = replace(context, request_sha256="0" * 64)
    elif field == "payload":
        snapshot = replace(snapshot, payload=snapshot.payload + b" ")
    elif field == "plan":
        execution_hash = "0" * 64
    elif field == "collection":
        binding_hash = "0" * 64
    else:
        canonical += b" "
    with pytest.raises(ValueError):
        compose_news_strategy(
            base_for(case),
            snapshot,
            canonical,
            context,
            execution_sha256=execution_hash,
            collection_binding_sha256=binding_hash,
            now=case.value.completed_at,
            check=lambda: None,
        )


def test_revocation_is_a_hard_stop_and_does_not_change_saved_results() -> None:
    case = fixture()
    value = compose(case)
    before = value.model_dump_json()

    def revoked() -> None:
        raise PermissionError("Current permission was revoked.")

    with pytest.raises(PermissionError, match="revoked"):
        value.model_input(now=case.value.completed_at, check=revoked)
    with pytest.raises(PermissionError, match="revoked"):
        compose_news_strategy(
            value.base,
            capture(case),
            case.canonical,
            case.value.context,
            execution_sha256=case.evidence.execution.sha256,
            collection_binding_sha256=case.value.binding.collection_binding_sha256,
            now=case.value.completed_at,
            check=revoked,
        )
    assert value.model_dump_json() == before


@pytest.mark.parametrize("field", ["original", "subjects", "synthetic", "future"])
def test_original_subject_and_time_mismatches_are_not_source_failures(
    field: str,
) -> None:
    case = fixture(source_failure=field == "subjects")
    value = compose(case).model_dump()
    if field == "subjects":
        value["base"]["decisions"] = ()
        value["base"]["profiles"] = ()
    elif field == "original":
        value["news"]["original"]["content_sha256"] = "0" * 64
    elif field == "synthetic":
        value["base"]["synthetic"] = False
    else:
        value["base"]["scope"]["as_of"] = case.value.completed_at + timedelta(seconds=1)
    with pytest.raises(ValueError):
        NewsStrategyBundle.model_validate(value)


def test_execution_expiry_does_not_expire_retained_results() -> None:
    case = fixture()
    value = compose(case)
    payload = value.model_input(
        now=case.evidence.execution.deadline_at + timedelta(seconds=1),
        check=lambda: None,
    )
    assert payload["news"]
    assert value.news == case.value
    with pytest.raises(ValueError, match="future"):
        value.model_input(
            now=case.value.completed_at - timedelta(microseconds=1), check=lambda: None
        )


def test_compose_checks_base_retention_at_current_time_not_only_c_completion() -> None:
    case = fixture(source_failure=True)
    base = base_for(case)
    assert isinstance(base, CompetitionBundle)
    raw = base.model_dump()
    deadline = case.value.completed_at + timedelta(seconds=1)
    raw["profiles"][0]["use"].update(
        version="strategic-igdb-profile-use-v1", retention_until=deadline
    )
    retained = CompetitionBundle.model_validate(raw)
    before = retained.model_dump_json(), case.value.to_bytes()
    with pytest.raises(ValueError, match="profile retention"):
        compose_news_strategy(
            retained,
            capture(case),
            case.canonical,
            case.value.context,
            execution_sha256=case.evidence.execution.sha256,
            collection_binding_sha256=case.value.binding.collection_binding_sha256,
            now=deadline,
            check=lambda: None,
        )
    assert (retained.model_dump_json(), case.value.to_bytes()) == before


def test_real_retention_deadline_is_not_extended() -> None:
    case = fixture(ongoing=False)
    value = compose(case)
    deadline = value.records[0].use.retention_until
    assert deadline is not None
    before = value.news.to_bytes()
    with pytest.raises(ValueError, match="retention"):
        value.model_input(now=deadline, check=lambda: None)
    assert value.news.to_bytes() == before


@pytest.mark.parametrize("phase", ["before", "projection", "release"])
def test_revocation_during_projection_never_releases_model_input(phase: str) -> None:
    case = fixture()
    value = compose(case)
    fail_at = {"before": 1, "projection": 2, "release": 3}[phase]
    calls = 0

    def check() -> None:
        nonlocal calls
        calls += 1
        if calls == fail_at:
            raise PermissionError("Stopped by current authority.")

    with pytest.raises(PermissionError, match="current authority"):
        value.model_input(now=case.value.completed_at, check=check)
    assert calls == fail_at


@pytest.mark.parametrize("state", ["reserved", "dispatched", "settled"])
def test_unknown_source_outcome_cannot_be_reclassified_as_ordinary_absence(
    state: str,
) -> None:
    case = fixture("empty")
    value = compose(case).model_dump()
    row = value["news"]["collection"][0]
    row.update(state=state, outcome=None)
    if state != "settled":
        row.update(observation=None, spent_usd_nano=None)
    with pytest.raises(ValueError, match="complete known source inventory"):
        NewsStrategyBundle.model_validate(value)


@pytest.mark.parametrize("boundary", ["count", "bytes", "duplicate"])
def test_combination_keeps_the_existing_evidence_and_byte_bounds(boundary: str) -> None:
    case = fixture()
    base = base_for(case)
    assert isinstance(base, StrategyBundle)
    first = base.evidence[0]
    text = "x" * 6000 if boundary == "bytes" else first.statement
    count = 192 if boundary == "count" else 170 if boundary == "bytes" else 1
    rows = [
        first.model_copy(
            update={
                "evidence_id": f"e-bound-{index}",
                "statement": text,
                "content_sha256": hashlib.sha256(text.encode()).hexdigest(),
            }
        )
        for index in range(count)
    ]
    if boundary == "duplicate":
        assert isinstance(case.value.outcome, ReviewedSavedNews)
        rows[0] = rows[0].model_copy(
            update={"evidence_id": case.value.outcome.artifact.records[0].evidence_id}
        )
    changed = StrategyBundle.model_validate(
        {
            **base.model_dump(),
            "evidence": tuple(row.model_dump() for row in rows),
            "metrics": (),
        }
    )
    if boundary == "bytes":
        assert len(changed.evidence) + 1 < 192
        assert len(changed.model_dump_json().encode()) > 1_048_576
    before = base.model_dump_json(), case.value.to_bytes()
    with pytest.raises(ValueError, match="fixed boundary"):
        NewsStrategyBundle(base=changed, news=case.value)
    assert (base.model_dump_json(), case.value.to_bytes()) == before
