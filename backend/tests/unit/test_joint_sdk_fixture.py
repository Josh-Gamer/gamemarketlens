"""Native PG model fixtures must satisfy the same strict wire schemas as production."""

from __future__ import annotations

import json

import httpx
import pytest
from openai.lib._parsing._responses import type_to_text_format_param

from game_market_intel.research_reports.joint_synthesis import (
    _bound_extraction,
    _bound_synthesis,
)
from tools.verification.joint_fixtures import JointSdkMock


@pytest.mark.parametrize("stage", ["extraction", "synthesis"])
def test_native_model_fixture_uses_complete_closed_choices(stage: str) -> None:
    ids = tuple(f"fact-{index:012x}" for index in range(64))
    critics = {"high": ids[:5], "low": ids[5:9]}
    model = (
        _bound_extraction(ids, critics)
        if stage == "extraction"
        else _bound_synthesis(ids)
    )
    evidence = (
        {
            "facts": [{"fact_id": key, "kind": "metadata"} for key in ids],
            "critic_candidates": critics,
        }
        if stage == "extraction"
        else {"candidates": [{"fact_id": key} for key in ids]}
    )
    # Only the pure MockTransport handler is needed; do not construct an SDK
    # client or open a socket in this offline fixture-contract regression.
    fake = object.__new__(JointSdkMock)
    fake.background = True
    fake.requests = []
    response = fake.wire(
        httpx.Request(
            "POST",
            "https://api.openai.com/v1/responses",
            json={
                "model": "gpt-6-luna",
                "store": True,
                "stream": False,
                "background": True,
                "tools": [],
                "tool_choice": "none",
                "reasoning": {"effort": "medium", "mode": "standard"},
                "max_output_tokens": 4096 if stage == "extraction" else 6144,
                "text": {"format": type_to_text_format_param(model)},
                "input": json.dumps(evidence),
            },
        )
    )
    content = response.json()["output"][0]["content"][0]["text"]
    parsed = model.model_validate_json(content)
    selected = parsed.model_dump()[
        "selected_fact_ids" if stage == "extraction" else "primary_fact_ids"
    ]
    assert selected == ids[: 48 if stage == "extraction" else 5]
    if stage == "extraction":
        selection = parsed.model_dump()["critic_selection"]
        assert selection["high"] == ids[:3] and selection["low"] == ids[5:8]
        assert selection["opinion_fact_ids"] == ids[:3] + ids[5:8]
    assert len(fake.requests) == 1
