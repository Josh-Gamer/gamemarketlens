"""Completion reads cannot turn missing/partial model evidence into success."""

import json
from copy import deepcopy
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.research_reports.news_completion_input import NewsCompletionInput
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    publishable_events,
)
from game_market_intel.research_reports.saved_news import ReviewedSavedNews
from game_market_intel.research_reports.strategy_contract import fingerprint

if TYPE_CHECKING:
    from test_saved_news import Fixture, fixture
else:
    from tests.unit.test_saved_news import Fixture, fixture


def captured(*, source_failure: bool = False) -> tuple[Fixture, NewsCompletionInput]:
    case = fixture("reviewed", source_failure=source_failure)
    outcome = case.value.outcome
    assert isinstance(outcome, ReviewedSavedNews)
    completion = case.evidence.model_completion
    assert completion is not None
    value = NewsCompletionInput(
        binding=outcome.model,
        records=outcome.artifact.records,
        attempt=case.evidence.after,
        observations=completion.observations,
        spent_usd_nano=completion.spent_usd_nano,
        closed_at=completion.completed_at,
        captured_at=completion.completed_at,
    )
    return case, value


@pytest.mark.parametrize("source_failure", [False, True])
def test_one_substantive_source_completion_keeps_root_and_success_unchanged(
    source_failure: bool,
) -> None:
    case, value = captured(source_failure=source_failure)
    before = value.attempt.model_dump_json()
    outcome = case.value.outcome
    assert isinstance(outcome, ReviewedSavedNews)
    assert len(value.records) == 1
    actual = value.complete(outcome.artifact)
    assert actual == case.evidence.model_completion
    assert actual.artifact_sha256 == fingerprint(
        outcome.artifact.model_dump(mode="json")
    )
    assert value.attempt.model_dump_json() == before
    assert not value.attempt.successful_report
    assert value.attempt.original == case.evidence.before.original


@pytest.mark.parametrize(
    "field", ["observations", "spent_usd_nano", "records", "attempt"]
)
def test_missing_captured_field_never_becomes_zero_or_empty(field: str) -> None:
    _, value = captured()
    raw = value.model_dump(mode="json")
    del raw[field]
    with pytest.raises(ValueError):
        NewsCompletionInput.model_validate_json(json.dumps(raw))


@pytest.mark.parametrize(
    "status", ["unknown", "incomplete", "failed", "cancelled", "in_progress"]
)
def test_paid_pair_with_noncompleted_response_is_not_completion(status: str) -> None:
    _, value = captured()
    raw = value.model_dump(mode="json")
    raw["observations"][1]["status"] = status
    with pytest.raises(ValueError):
        NewsCompletionInput.model_validate_json(json.dumps(raw))


@pytest.mark.parametrize("field", ["response_id", "binding"])
def test_duplicate_role_or_response_is_rejected(field: str) -> None:
    _, value = captured()
    raw = value.model_dump(mode="json")
    raw["observations"][1][field] = deepcopy(raw["observations"][0][field])
    with pytest.raises(ValueError):
        NewsCompletionInput.model_validate_json(json.dumps(raw))


@pytest.mark.parametrize("spent", [None, True, "1", -1, 2])
def test_missing_coerced_or_changed_daily_fee_is_rejected(
    spent: None | bool | str | int,
) -> None:
    _, value = captured()
    raw = value.model_dump(mode="json")
    raw["spent_usd_nano"][0] = spent
    with pytest.raises(ValueError):
        NewsCompletionInput.model_validate_json(json.dumps(raw))


@pytest.mark.parametrize("key", ["owner_user_id", "attempt_id", "request_sha256"])
def test_cross_owner_request_or_changed_request_binding_is_rejected(key: str) -> None:
    _, value = captured()
    raw = value.model_dump(mode="json")
    raw["binding"][key] = "0" * 64 if key == "request_sha256" else str(uuid4())
    with pytest.raises(ValueError):
        NewsCompletionInput.model_validate_json(json.dumps(raw))


def test_no_evidence_or_duplicate_records_cannot_complete_paid_news() -> None:
    _, value = captured()
    for records in ((), value.records * 2):
        with pytest.raises(ValueError):
            NewsCompletionInput.model_validate(
                {**value.model_dump(), "records": records}
            )


def test_excluded_analysis_is_retained_without_inventing_complete_success() -> None:
    case, value = captured(source_failure=True)
    outcome = case.value.outcome
    assert isinstance(outcome, ReviewedSavedNews)
    raw = outcome.artifact.model_dump(mode="json")
    raw["review"]["decisions"][0]["status"] = "reject"
    raw["roles"][1]["output_sha256"] = fingerprint(raw["review"])
    artifact = NewsEventArtifact.model_validate_json(json.dumps(raw))
    completed = value.complete(artifact)
    assert completed.artifact_sha256 == fingerprint(artifact.model_dump(mode="json"))
    assert artifact.review.decisions[0].status == "reject"
    assert (
        publishable_events(
            artifact,
            owner_user_id=artifact.owner_user_id,
            channel="web",
            now=value.captured_at,
            check=lambda: None,
        )
        == ()
    )
    assert value.attempt.original == case.evidence.before.original
    assert value.attempt.result is None and not value.attempt.successful_report


def test_fixed_capture_clock_and_settlement_bounds_remain() -> None:
    _, value = captured()
    for edits in (
        {"closed_at": value.binding.created_at - timedelta(seconds=1)},
        {"captured_at": value.closed_at - timedelta(microseconds=1)},
        {"captured_at": value.binding.deadline_at},
    ):
        with pytest.raises(ValueError):
            NewsCompletionInput.model_validate({**value.model_dump(), **edits})


def test_mutated_typed_capture_cannot_skip_validation_or_bind_other_artifact() -> None:
    case, value = captured()
    outcome = case.value.outcome
    assert isinstance(outcome, ReviewedSavedNews)
    bad = value.model_copy(update={"spent_usd_nano": (0, 0)})
    with pytest.raises(ValueError):
        bad.complete(outcome.artifact)
    for edits in (
        {"analysis_id": "news-" + uuid4().hex},
        {"generated_at": value.closed_at + timedelta(seconds=1)},
        {"product_request_id": str(uuid4())},
    ):
        with pytest.raises(ValueError):
            value.complete(outcome.artifact.model_copy(update=edits))
