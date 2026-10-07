"""Request-local ID enums prevent hallucinated references without model retries."""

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
        "selected_fact_ids": [FACT, HIGH, LOW],
        "critic_selection": {
            "high": [HIGH],
            "low": [LOW],
            "opinion": "Synthetic narrow observation.",
            "opinion_fact_ids": [HIGH, LOW],
        },
    }


def allowed(schema: dict[str, Any]) -> set[str]:
    return set(schema["enum"]) if "enum" in schema else {schema["const"]}


def test_actual_sdk_schema_binds_facts_and_critic_bands() -> None:
    content = _bound_extraction((FACT, HIGH, LOW), {"high": (HIGH,), "low": (LOW,)})
    wire = type_to_text_format_param(content)
    assert wire is not None and wire["type"] == "json_schema"
    assert wire["name"] == "JointExtractionContent" and wire["strict"] is True
    schema = cast(dict[str, Any], wire["schema"])
    assert allowed(schema["properties"]["selected_fact_ids"]["items"]) == {
        FACT,
        HIGH,
        LOW,
    }
    critic = schema["$defs"]["CriticSelection"]["properties"]
    assert allowed(critic["high"]["items"]) == {HIGH}
    assert allowed(critic["low"]["items"]) == {LOW}
    assert allowed(critic["opinion_fact_ids"]["items"]) == {HIGH, LOW}
    assert content.model_validate_json(json.dumps(extraction())).selected_fact_ids == (
        FACT,
        HIGH,
        LOW,
    )


@pytest.mark.parametrize("fault", ["foreign", "wrong_band", "opinion_metadata"])
def test_invalid_reference_is_rejected_at_structured_boundary(fault: str) -> None:
    content = _bound_extraction((FACT, HIGH, LOW), {"high": (HIGH,), "low": (LOW,)})
    value = extraction()
    if fault == "foreign":
        value["selected_fact_ids"] = [FOREIGN]
    elif fault == "wrong_band":
        value["critic_selection"]["high"] = [LOW]
    else:
        value["critic_selection"]["opinion_fact_ids"] = [FACT]
    with pytest.raises(ValidationError):
        content.model_validate_json(json.dumps(value))


def test_no_eligible_facts_or_critics_allow_only_empty_arrays() -> None:
    content = _bound_extraction((), {"high": (), "low": ()})
    empty = {
        "selected_fact_ids": [],
        "critic_selection": {
            "high": [],
            "low": [],
            "opinion": None,
            "opinion_fact_ids": [],
        },
    }
    assert content.model_validate_json(json.dumps(empty)).selected_fact_ids == ()
    wire = type_to_text_format_param(content)
    assert wire is not None and wire["type"] == "json_schema"
    schema = cast(dict[str, Any], wire["schema"])
    assert schema["properties"]["selected_fact_ids"]["maxItems"] == 0
    with pytest.raises(ValidationError):
        content.model_validate_json(json.dumps(extraction()))


def test_synthesis_accepts_only_its_selected_primary_candidates() -> None:
    content = _bound_synthesis((FACT, HIGH))
    wire = type_to_text_format_param(content)
    assert wire is not None and wire["type"] == "json_schema"
    assert wire["name"] == "JointSynthesisContent"
    schema = cast(dict[str, Any], wire["schema"])
    ids = schema["properties"]["primary_fact_ids"]
    assert allowed(ids["items"]) == {FACT, HIGH}
    assert ids["minItems"] == 1 and ids["maxItems"] == 2
    assert content(primary_fact_ids=(HIGH,)).primary_fact_ids == (HIGH,)
    for values in ((LOW,), (), (FACT, HIGH, FACT)):
        with pytest.raises(ValidationError):
            content(primary_fact_ids=values)


def test_concurrent_requests_do_not_share_candidate_enums() -> None:
    def build(key: str) -> set[str]:
        content = _bound_synthesis((key,))
        assert content(primary_fact_ids=(key,)).primary_fact_ids == (key,)
        other = FOREIGN if key != FOREIGN else FACT
        with pytest.raises(ValidationError):
            content(primary_fact_ids=(other,))
        return allowed(
            content.model_json_schema()["properties"]["primary_fact_ids"]["items"]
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
