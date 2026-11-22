"""Closed request-local choices prevent invalid references without model retries."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from typing import Any, cast

import pytest
from openai.lib._parsing._responses import type_to_text_format_param
from pydantic import ValidationError

from game_market_intel.api.bff_direct_research_http import _service_failure
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.joint_synthesis import (
    _bound_extraction,
    _bound_synthesis,
    _unique_subset,
)

FACT = "fact-000000000001"
HIGH = "fact-000000000002"
LOW = "fact-000000000003"
FOREIGN = "fact-000000000099"


def extraction() -> dict[str, Any]:
    return {
        "selected_fact_ids": {FACT: True, HIGH: True, LOW: True},
        "critic_selection": {
            "high": {"excerpt_1": {"fact_id": HIGH, "cite_in_opinion": True}},
            "low": {"excerpt_1": {"fact_id": LOW, "cite_in_opinion": False}},
            "opinion": "Synthetic narrow observation.",
        },
    }


def allowed(schema: dict[str, Any]) -> set[str]:
    assert schema["type"] == "object" and schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])
    assert all(field["type"] == "boolean" for field in schema["properties"].values())
    assert "uniqueItems" not in schema
    return set(schema["properties"])


def test_actual_sdk_schema_binds_facts_and_critic_bands() -> None:
    content = _bound_extraction((FACT, HIGH, LOW), {"high": (HIGH,), "low": (LOW,)})
    wire = type_to_text_format_param(content)
    assert wire is not None and wire["type"] == "json_schema"
    assert wire["name"] == "JointExtractionContent" and wire["strict"] is True
    schema = cast(dict[str, Any], wire["schema"])
    assert allowed(schema["properties"]["selected_fact_ids"]) == {FACT, HIGH, LOW}
    defs = schema["$defs"]
    assert set(defs["JointCriticChoices"]["required"]) == {"high", "low", "opinion"}
    for band, fact in (("high", HIGH), ("low", LOW)):
        slots = defs[f"JointCriticSlots_{band}"]
        assert slots["additionalProperties"] is False
        assert slots["required"] == ["excerpt_1"]
        assert slots["properties"]["excerpt_1"]["anyOf"] == [
            {"$ref": f"#/$defs/JointCriticExcerpt_{band}"},
            {"type": "null"},
        ]
        entry = defs[f"JointCriticExcerpt_{band}"]
        assert entry["additionalProperties"] is False
        assert set(entry["required"]) == {"fact_id", "cite_in_opinion"}
        assert entry["properties"]["fact_id"]["const"] == fact
        assert entry["properties"]["cite_in_opinion"]["type"] == "boolean"
    parsed = content.model_validate_json(json.dumps(extraction()))
    assert parsed.selected_fact_ids == (FACT, HIGH, LOW)
    assert parsed.critic_selection.high == (HIGH,)
    assert parsed.critic_selection.low == (LOW,)
    assert parsed.critic_selection.opinion_fact_ids == (HIGH,)


@pytest.mark.parametrize("fault", ["foreign", "wrong_band", "opinion_metadata"])
def test_invalid_reference_is_rejected_at_structured_boundary(fault: str) -> None:
    content = _bound_extraction((FACT, HIGH, LOW), {"high": (HIGH,), "low": (LOW,)})
    value = extraction()
    if fault == "foreign":
        value["selected_fact_ids"][FOREIGN] = False
    elif fault == "wrong_band":
        value["critic_selection"]["high"]["excerpt_1"]["fact_id"] = LOW
    else:
        value["critic_selection"]["opinion_fact_ids"] = {FACT: True}
    with pytest.raises(ValidationError):
        content.model_validate_json(json.dumps(value))


@pytest.mark.parametrize("fault", ["none", "no_citation", "no_opinion", "duplicate"])
def test_optional_opinion_shares_the_six_actual_excerpt_choices(fault: str) -> None:
    facts = tuple(f"fact-{i:012x}" for i in range(39))
    bands = {"high": facts[:5], "low": facts[5:9]}
    model = _bound_extraction(facts, bands)
    selected = {key: i < 26 for i, key in enumerate(facts)}
    choices = {
        band: {
            f"excerpt_{i + 1}": {"fact_id": key, "cite_in_opinion": True}
            for i, key in enumerate(reversed(ids[:3]))
        }
        for band, ids in bands.items()
    }
    opinion = None if fault == "no_opinion" else "Synthetic bounded observation."
    if fault == "no_citation":
        for group in choices.values():
            for item in group.values():
                item["cite_in_opinion"] = False
    if fault == "duplicate":
        choices["high"]["excerpt_1"] = choices["high"]["excerpt_2"]
    result = json.dumps(
        {
            "selected_fact_ids": selected,
            "critic_selection": {**choices, "opinion": opinion},
        }
    )
    if fault != "none":
        with pytest.raises(ValidationError):
            model.model_validate_json(result)
        return
    parsed = model.model_validate_json(result)
    assert parsed.selected_fact_ids == facts[:26]
    assert parsed.critic_selection.opinion_fact_ids == facts[:3] + facts[5:8]


def test_empty_critic_bands_accept_only_empty_objects() -> None:
    content = _bound_extraction((), {"high": (), "low": ()})
    empty: dict[str, Any] = {
        "selected_fact_ids": {},
        "critic_selection": {
            "high": {},
            "low": {},
            "opinion": None,
        },
    }
    assert content.model_validate_json(json.dumps(empty)).selected_fact_ids == ()
    wire = type_to_text_format_param(content)
    assert wire is not None and wire["type"] == "json_schema"
    schema = cast(dict[str, Any], wire["schema"])
    assert allowed(schema["properties"]["selected_fact_ids"]) == set()
    with pytest.raises(ValidationError):
        content.model_validate_json(json.dumps(extraction()))


def test_synthesis_accepts_only_its_selected_primary_candidates() -> None:
    content = _bound_synthesis((FACT, HIGH))
    wire = type_to_text_format_param(content)
    assert wire is not None and wire["type"] == "json_schema"
    assert wire["name"] == "JointSynthesisContent"
    schema = cast(dict[str, Any], wire["schema"])
    ids = schema["properties"]["primary_fact_ids"]
    assert allowed(ids) == {FACT, HIGH}
    assert content.model_validate_json(
        json.dumps({"primary_fact_ids": {FACT: False, HIGH: True}})
    ).primary_fact_ids == (HIGH,)
    assert content(primary_fact_ids=(HIGH,)).primary_fact_ids == (HIGH,)
    for values in ((LOW,), (), (FACT, HIGH, FACT)):
        with pytest.raises(ValidationError):
            content(primary_fact_ids=values)


def test_concurrent_requests_do_not_share_candidate_choices() -> None:
    def build(key: str) -> set[str]:
        content = _bound_synthesis((key,))
        assert content(primary_fact_ids=(key,)).primary_fact_ids == (key,)
        other = FOREIGN if key != FOREIGN else FACT
        with pytest.raises(ValidationError):
            content(primary_fact_ids=(other,))
        return allowed(
            content.model_json_schema()["$defs"]["JointChoices_primary_fact_ids"]
        )

    with ThreadPoolExecutor(max_workers=3) as executor:
        assert list(executor.map(build, (FACT, HIGH, FOREIGN))) == [
            {FACT},
            {HIGH},
            {FOREIGN},
        ]


@pytest.mark.parametrize("ids", [(), (FACT, FACT)])
def test_invalid_synthesis_catalog_fails_before_dispatch(ids: tuple[str, ...]) -> None:
    with pytest.raises(JointStop):
        _bound_synthesis(ids)


@pytest.mark.parametrize("ids", [(FOREIGN,), (FACT, FACT)])
def test_semantic_guard_still_rejects_bypassed_schema_and_reports_validation(
    ids: tuple[str, ...],
) -> None:
    with pytest.raises(JointStop) as caught:
        _unique_subset(ids, {FACT})
    response = _service_failure(caught.value, operation="available")
    assert response.status_code == 503
    error = json.loads(bytes(response.body))["errors"][0]
    assert error["code"] == "report_result_unavailable"
    assert (
        error["message"]
        == "The generated report could not be validated for publication."
    )
    assert FOREIGN not in bytes(response.body).decode()
