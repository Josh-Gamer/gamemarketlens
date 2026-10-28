"""Reading metadata cannot upgrade partial accounting or erase historical facts."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest
from pydantic import ValidationError

from game_market_intel.administration_incidents import (
    ProductEvent,
    ProductFacts,
    ProductOutcomeFacts,
)
from game_market_intel.daily_product_usage import VerifiedOriginalLanguage
from game_market_intel.product_reading_outcome import saved_reading_outcome

if TYPE_CHECKING:
    from test_daily_product_usage import NOW, attempt, run_stages, successful
    from test_product_reading_outcome import saved_attempt
else:
    from tests.unit.test_daily_product_usage import NOW, attempt, run_stages, successful
    from tests.unit.test_product_reading_outcome import saved_attempt


def facts(**changes: object) -> dict[str, object]:
    return (
        dict(
            product_kind="report",
            action="abandon",
            closed=True,
            complete_saved=False,
            original_saved=True,
            held_units=0,
            actual_units=3,
            unknown_stages=0,
            dispatched_stages=3,
        )
        | changes
    )


def event(value: dict[str, object]) -> ProductEvent:
    return ProductEvent.model_validate_json(
        json.dumps(
            dict(
                revision=1,
                event="product_updated",
                occurred_at=NOW.isoformat(),
                recorded_at=NOW.isoformat(),
                facts=value,
            )
        )
    )


def test_legacy_facts_remain_exact_without_a_reconstructed_outcome() -> None:
    value = event(facts())
    assert type(value.facts) is ProductFacts
    assert value.facts.model_dump(mode="json") == facts()


@pytest.mark.parametrize("outcome", ["outputs_received", "interrupted", "unknown"])
def test_known_and_unknown_reading_metadata_never_claims_complete_success(
    outcome: str,
) -> None:
    value = event(facts(reading_outcome=outcome))
    assert type(value.facts) is ProductOutcomeFacts
    assert value.facts.reading_outcome == outcome
    assert value.facts.complete_saved is False


@pytest.mark.parametrize(
    "change",
    [
        {"closed": False},
        {"original_saved": False},
        {"complete_saved": True},
        {"held_units": 1},
        {"unknown_stages": 1},
        {"reading_outcome": "complete"},
        {"reading_outcome": None},
        {"response_text": "private"},
    ],
)
def test_inconsistent_outcome_does_not_fall_back_to_the_legacy_shape(
    change: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        event(facts(reading_outcome="outputs_received") | change)


def test_retained_unknown_money_is_not_relabelled_as_zero_or_interrupted() -> None:
    value = event(facts(reading_outcome="unknown", held_units=10, unknown_stages=1))
    assert value.facts.held_units == 10 and value.facts.unknown_stages == 1
    with pytest.raises(ValidationError):
        event(facts(reading_outcome="interrupted", held_units=10, unknown_stages=1))


def test_domain_classifier_keeps_complete_running_and_unsaved_outside_partial() -> None:
    for value in (
        attempt(),
        run_stages(attempt()),
        successful(attempt()),
        attempt().fail_after_fencing(NOW + timedelta(seconds=1)),
    ):
        before = value.model_dump_json()
        assert saved_reading_outcome(value) is None
        assert value.model_dump_json() == before


@pytest.mark.parametrize("interrupted", [False, True])
def test_domain_classifier_preserves_saved_report_money_and_partial_counter(
    interrupted: bool,
) -> None:
    value = saved_attempt(interrupted)
    before = value.model_dump_json()
    assert saved_reading_outcome(value) == (
        "interrupted" if interrupted else "outputs_received"
    )
    assert value.result is None and not value.successful_report
    assert value.original is not None and value.held_units == 0
    assert value.model_dump_json() == before


def test_verified_native_language_is_not_an_unfinished_model_stage() -> None:
    value = attempt()
    for stage in ("extraction", "synthesis"):
        value = value.dispatch(stage, NOW).settle(stage, 1, NOW)
    value = value.bind_original("report-000000000001", "a" * 64, NOW)
    assert value.original is not None
    value = value.accept_original_language(
        VerifiedOriginalLanguage(
            original=value.original, language="en", verified_at=NOW
        )
    ).fail_after_fencing(NOW + timedelta(seconds=1))
    assert saved_reading_outcome(value) == "outputs_received"
    assert value.spent_units == 2 and not value.successful_report
