"""Synthetic anonymous synchronous model wire, accounting and isolation checks."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    Panel,
    Request,
)
from game_market_intel.services.experiment_review import ReviewCall, prepare, protocol

if TYPE_CHECKING:
    from test_experiment_blind import response
    from test_experiment_protocol import NOW
    from test_experiment_rounds import panel
else:
    from tests.unit.test_experiment_blind import response
    from tests.unit.test_experiment_protocol import NOW
    from tests.unit.test_experiment_rounds import panel


def setup_review() -> tuple[Panel, Request]:
    p = panel("number")
    rules = p.batch.rules.model_copy(update={"review_protocol": protocol()})
    plan = p.cases[0].plan.model_copy(update={"rules": rules})
    batch = p.batch.model_copy(update={"rules": rules})
    pinned = replace(p, batch=batch, cases=(replace(p.cases[0], plan=plan),))
    request = pinned.advance((), expected=pinned.key, at=NOW).next_vote
    assert request
    return pinned, request


def _prepare(p: Panel, ask: Request, held: int) -> ReviewCall:
    return prepare(
        p,
        (),
        pinned=p.key,
        at=NOW,
        request=ask.key,
        nonce=ask.nonce,
        operation=uuid4(),
        reserved=held,
        policy=calibrated_cost_policy(synthetic=True),
    )


def _reply(call: ReviewCall) -> Row:
    return dict(
        id="resp_fixture",
        status="completed",
        model=call.binding.model,
        metadata=call.envelope()["metadata"],
        store=False,
        background=False,
        tools=[],
        tool_choice="none",
        service_tier="default",
        usage=dict(
            input_tokens=1450,
            output_tokens=210,
            total_tokens=1660,
            input_tokens_details=dict(cached_tokens=0, cache_write_tokens=0),
            output_tokens_details=dict(reasoning_tokens=0),
        ),
        output=[
            dict(
                type="message",
                status="completed",
                content=[
                    dict(
                        type="output_text",
                        text=response(call.ask.packet).model_dump_json(),
                    )
                ],
            )
        ],
    )


def test_review_wire_uses_a_new_context_no_storage_and_full_price_bound() -> None:
    p, ask = setup_review()
    call = _prepare(p, ask, charges()[-1])
    value = call.envelope()
    assert value["input"] == ask.packet.body
    assert value["store"] is False and value["background"] is False
    assert value["tools"] == [] and value["tool_choice"] == "none"
    assert value["truncation"] == "disabled" and value["stream"] is False
    assert (
        value["max_output_tokens"] == 32768
        and value["text"]["format"]["strict"] is True
    )
    assert not set(value) & {
        "previous_response_id",
        "conversation",
        "prompt_cache_key",
        "user",
        "files",
    }
    assert not any(
        k in str(value)
        for k in (
            p.key,
            ask.nonce,
            ask.key,
            ask.packet.assignment.display.reviewer,
            str(p.batch.owner),
        )
    )
    with pytest.raises(ResearchCostUnavailable):
        call.cost.check_request("synthesis", value)
    for patch in (
        {"store": True},
        {"background": True},
        {"tools": [{"type": "web_search"}]},
        {"previous_response_id": "other"},
        {"conversation": "any"},
        {"stream": True},
    ):
        altered = {**value, **patch}
        metadata = altered.pop("metadata")
        altered["metadata"] = {**metadata, "gml_request_sha256": digest(altered)}
        with pytest.raises(ResearchCostUnavailable):
            call.cost.check_blind_request(altered)
    raw = _reply(call)
    result = call.observe(raw)
    assert (
        result.state == "answered"
        and result.actual == call.cost.usage_cost("synthesis", raw)
        and result.actual
    )
    assert result.actual < call.reserved and result.bill
    receipt = call.receipt(raw, settled_result=result.key, accounting=digest("settled"))
    next_vote = p.advance((receipt,), expected=p.key, at=NOW).next_vote
    assert next_vote and next_vote.ordinal == 2
    with pytest.raises(ValueError):
        call.receipt(
            raw,
            settled_result=digest("foreign settlement"),
            accounting=digest("unrelated"),
        )
    for amount in (call.reserved - 1, call.reserved + 1):
        with pytest.raises(ValueError):
            _prepare(p, ask, amount)
    with pytest.raises(ValueError):
        _prepare(p, replace(ask, nonce=digest("other")), call.reserved)
    with pytest.raises(ValueError):
        _prepare(panel("mixed"), ask, call.reserved)


def test_charge_even_when_invalid_hold_when_usage_is_not_proved() -> None:
    p, ask = setup_review()
    call = _prepare(p, ask, charges()[-1])
    raw = _reply(call)
    invalid: tuple[Row, ...] = (
        {"output": []},
        {"status": "incomplete"},
        {"store": True},
        {"previous_response_id": "prev"},
        {"tools": ["lookup"]},
        {"conversation": "prior"},
    )
    for patch in invalid:
        damaged = {**raw, **patch}
        result = call.observe(damaged)
        assert (
            result.state == "invalid"
            and result.actual
            and result.bill
            and not result.response
        )
        with pytest.raises(ValueError):
            call.receipt(
                damaged, settled_result=result.key, accounting=digest("charge")
            )
    for text, rule in (
        ("{", "panel_json"),
        ('{"reason":"private synthetic wording"}', "panel_schema"),
        ('{"reason":"A","reason":"B"}', "panel_json"),
        ('{"left":[{"points":0,"points":2}]}', "panel_json"),
        ('{"left":[{"points":NaN}]}', "panel_json"),
        ('{"left":[{"points":Infinity}]}', "panel_json"),
    ):
        corrupt = _reply(call)
        corrupt["output"][0]["content"][0]["text"] = text
        rejected = call.observe(corrupt)
        assert rejected.failure and rejected.failure.code == rule
        assert rejected.failure.model_dump() == {"code": rule}
        assert rejected.response is None and rejected.actual
    isolated = call.observe({**raw, "store": True, "output": []})
    assert isolated.failure and isolated.failure.code == "panel_isolation"
    terminal = call.observe({**raw, "status": "incomplete", "store": True})
    assert terminal.failure and terminal.failure.code == "provider_terminal"
    uncertain: tuple[Row, ...] = (
        {"usage": {}},
        {"status": "queued"},
        {"service_tier": "unknown"},
    )
    for patch in uncertain:
        unknown = call.observe({**raw, **patch})
        assert (
            unknown.state == "unknown"
            and unknown.actual is None
            and not unknown.response
        )
    with pytest.raises(ValueError):
        call.observe({**raw, "metadata": {}})
