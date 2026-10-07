"""Boolean wire choices are unique while canonical evidence and limits stay strict."""

from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.joint_synthesis import (
    EXTRACTION_INSTRUCTIONS,
    EXTRACTION_VERSION,
    SYNTHESIS_INSTRUCTIONS,
    SYNTHESIS_VERSION,
    JointExtractionContent,
    _bound_extraction,
    _bound_synthesis,
)

FACT = "fact-000000000001"
OTHER = "fact-000000000002"


def payload(choices: object) -> dict[str, Any]:
    return {
        "selected_fact_ids": choices,
        "critic_selection": {
            "high": {},
            "low": {},
            "opinion": None,
            "opinion_fact_ids": {},
        },
    }


@pytest.mark.parametrize("value", [None, 0, 1, "true", [], {}])
def test_choice_values_are_strict_booleans(value: object) -> None:
    model = _bound_extraction((FACT,), {"high": (), "low": ()})
    with pytest.raises(ValidationError):
        model.model_validate_json(json.dumps(payload({FACT: value})))


@pytest.mark.parametrize("choices", [{}, [], [FACT], [FACT, FACT], {OTHER: False}])
def test_missing_foreign_and_duplicate_array_choices_fail(choices: object) -> None:
    model = _bound_extraction((FACT,), {"high": (), "low": ()})
    with pytest.raises(ValidationError):
        model.model_validate_json(json.dumps(payload(choices)))


def test_false_choices_are_omitted_and_saved_contract_remains_array_based() -> None:
    model = _bound_extraction((FACT, OTHER), {"high": (), "low": ()})
    result = model.model_validate_json(json.dumps(payload({OTHER: True, FACT: False})))
    assert result.selected_fact_ids == (OTHER,)
    dumped = json.loads(result.model_dump_json())
    assert dumped["selected_fact_ids"] == [OTHER]
    assert dumped["critic_selection"] == {
        "high": [],
        "low": [],
        "opinion": None,
        "opinion_fact_ids": [],
    }
    assert JointExtractionContent.model_validate_json(
        result.model_dump_json()
    ).selected_fact_ids == (OTHER,)


def test_choice_order_is_catalog_order_and_each_id_occurs_once() -> None:
    model = _bound_extraction((FACT, OTHER), {"high": (), "low": ()})
    result = model.model_validate_json(json.dumps(payload({OTHER: True, FACT: True})))
    assert result.selected_fact_ids == (FACT, OTHER)


def test_fact_limit_counts_true_choices_without_truncating_them() -> None:
    ids = tuple(f"fact-{index:012x}" for index in range(49))
    model = _bound_extraction(ids, {"high": (), "low": ()})
    value = {key: index < 48 for index, key in enumerate(ids)}
    assert (
        len(model.model_validate_json(json.dumps(payload(value))).selected_fact_ids)
        == 48
    )
    value[ids[-1]] = True
    with pytest.raises(ValidationError):
        model.model_validate_json(json.dumps(payload(value)))


@pytest.mark.parametrize("count", [0, 6])
def test_primary_selection_still_requires_one_to_five_true_choices(count: int) -> None:
    ids = tuple(f"fact-{index:012x}" for index in range(6))
    model = _bound_synthesis(ids)
    value = {"primary_fact_ids": {key: index < count for index, key in enumerate(ids)}}
    with pytest.raises(ValidationError):
        model.model_validate_json(json.dumps(value))


def test_critic_band_limit_still_rejects_four_selected_choices() -> None:
    ids = tuple(f"fact-{index:012x}" for index in range(4))
    model = _bound_extraction(ids, {"high": ids, "low": ()})
    value = payload({key: True for key in ids})
    value["critic_selection"]["high"] = {key: True for key in ids}
    value["critic_selection"]["opinion_fact_ids"] = {key: False for key in ids}
    with pytest.raises(ValidationError):
        model.model_validate_json(json.dumps(value))


def test_versioned_prompts_explain_choices_and_keep_original_selection_limits() -> None:
    assert EXTRACTION_VERSION.endswith("-v3") and SYNTHESIS_VERSION.endswith("-v3")
    assert "at most 48" in EXTRACTION_INSTRUCTIONS
    assert "one to five" in SYNTHESIS_INSTRUCTIONS
    assert "true" in EXTRACTION_INSTRUCTIONS and "false" in EXTRACTION_INSTRUCTIONS
    assert "true" in SYNTHESIS_INSTRUCTIONS and "false" in SYNTHESIS_INSTRUCTIONS
