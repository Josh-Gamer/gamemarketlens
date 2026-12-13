"""Provider wire contract from synthetic material, no network or credentials."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.quality_pair.claim_graph import wording
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.experiment_candidate import (
    Candidate,
    candidate,
)
from game_market_intel.research_reports.quality_pair.experiment_protocol import (
    Lease,
    Receipt,
    Run,
)
from game_market_intel.research_reports.quality_pair.experiment_stream import (
    Observation,
    Stream,
)
from game_market_intel.services.experiment_responses import Invocation, dispatched

if TYPE_CHECKING:
    from test_experiment_protocol import NOW, start
    from test_experiment_stream import independent, offers, respond
else:
    from tests.unit.test_experiment_protocol import NOW, start
    from tests.unit.test_experiment_stream import independent, offers, respond


def simulated(stream: Stream, task: Candidate, mode: str) -> Row:
    req = task.request
    answer: Row = json.loads(respond(stream, req, mode))
    if "decisions" in answer:
        for vote in answer["decisions"]:
            del vote["version"]
            for checked in vote["checked"]:
                source = req.packet["evidence"][checked["evidence"]]["statement"]
                checked["excerpt"] = source[checked.pop("start") : checked.pop("end")]
                del checked["span_sha256"]
            for grade in vote["fields"]:
                del grade["reading_sha256"], grade["source_sha256"]
        return {"decisions": answer["decisions"]}
    if req.slot.purpose in ("language", "language_revision"):
        return {
            "items": [
                dict(
                    unit_id=key,
                    fields=[f.model_dump(mode="json") for f in wording(answer[key])],
                )
                for key in task.editable
            ]
        }
    return answer


def response(stream: Stream, inv: Invocation, mode: str) -> Row:
    n = inv.op.slot.ordinal
    return dict(
        model="gpt-6-luna",
        service_tier="default",
        status="completed",
        metadata=inv.envelope()["metadata"],
        id="resp_" + inv.op.operation_id.hex,
        usage=dict(
            input_tokens=1100 + n,
            output_tokens=200 + n,
            total_tokens=1300 + 2 * n,
            input_tokens_details=dict(cache_write_tokens=0, cached_tokens=0),
            output_tokens_details=dict(reasoning_tokens=0),
        ),
        output=[
            dict(
                type="message",
                status="completed",
                content=[
                    dict(
                        type="output_text",
                        text=encoded(simulated(stream, inv.task, mode)),
                    )
                ],
            )
        ],
    )


def fixture() -> tuple[Stream, Run, Lease, Invocation]:
    stream = Stream(independent())
    prior, lease = start(uuid4())
    spec = stream.inputs.spec
    grant = prior.grant.model_copy(update={"spec_sha256": spec.root})
    run = Run(spec=spec, grant=grant, history=())
    task = candidate(stream)
    op = run.next_operation(lease, NOW, task.request.pin)
    sent = Receipt(
        operation=op,
        worker=lease.worker,
        fence=lease.fence,
        day=NOW.date(),
        at=NOW,
        state="unknown",
        held=op.slot.node.reserve,
        actual=None,
        observation_sha256=None,
        output_sha256=None,
        decision=None,
    )
    dispatched_run = Run(spec=spec, grant=grant, history=(sent,))
    return (
        stream,
        dispatched_run,
        lease,
        dispatched(stream, dispatched_run, lease, NOW, calibrated_cost_policy()),
    )


def test_observe_identity_lifetime_and_unknown_usage() -> None:
    stream, run, lease, inv = fixture()
    raw = response(stream, inv, "clean")
    assert "baseline" not in inv.envelope()["input"]
    assert all(key not in str(inv.envelope()) for key in stream.inputs.spec.baseline)
    pending = inv.observe({**raw, "status": "queued", "output": [], "usage": None})
    assert pending.state == "pending"
    assert pending.actual is None and pending.body is None
    change: Row
    for change in (
        dict(id="resp_other"),
        dict(model="other"),
        dict(metadata={}),
        dict(status="unknown"),
    ):
        with pytest.raises(ValueError):
            inv.observe({**raw, **change}, previous=pending)
    obs = inv.observe(raw, previous=pending)
    assert obs.state == "answered" and obs.actual == 210600
    assert obs.key(inv.op) != pending.key(inv.op)
    assert raw["id"] not in repr(obs)
    with pytest.raises(ValueError):
        inv.observe(raw, previous=obs)
    for modified in (
        None,
        {**raw["usage"], "input_tokens": True},
        {**raw["usage"], "total_tokens": 0},
        {**raw["usage"], "extra": 1},
    ):
        held = inv.observe({**raw, "usage": modified})
        assert held.state == "usage_unknown"
        assert held.actual is None and held.body is None
    assert inv.observe({**raw, "service_tier": "flex"}).state == "usage_unknown"
    for status in ("failed", "incomplete", "cancelled"):
        failed = inv.observe({**raw, "status": status})
        assert (
            failed.state == "invalid"
            and failed.actual == obs.actual
            and failed.body == "null"
        )
    for changed in (
        lease.model_copy(update={"worker": uuid4()}),
        lease.model_copy(update={"fence": 2}),
        lease.model_copy(update={"until": NOW}),
    ):
        with pytest.raises(ValueError):
            dispatched(stream, run, changed, NOW, inv.cost)
    with pytest.raises(ValueError):
        dispatched(stream, run.model_copy(update={"history": ()}), lease, NOW, inv.cost)
    with pytest.raises(ResearchCostUnavailable):
        dispatched(
            stream, run, lease, NOW, inv.cost.model_copy(update={"request_bytes": 1024})
        )
    inv.task.packet.wire["model"] = "different"
    with pytest.raises(ValueError):
        inv.observe(raw)


def test_invalid_output_never_forgives_known_usage() -> None:
    stream, _, _, inv = fixture()
    raw = response(stream, inv, "clean")
    data = simulated(stream, inv.task, "clean")
    vote = data["decisions"][0]
    vote["checked"][0]["excerpt"] = "not present"
    for bad in (encoded(data), '{"decisions":[],"decisions":[]}', "{}", "NaN"):
        raw["output"][0]["content"][0]["text"] = bad
        invalid = inv.observe(raw)
        assert (
            invalid.state == "invalid"
            and invalid.actual == 210600
            and invalid.body == "null"
        )


@pytest.mark.parametrize(
    ("mode", "count"), [("clean", 7), ("shared", 9), ("mixed", 10), ("number", 9)]
)
def test_candidate_matches_existing_review_and_revision_rules(
    mode: str, count: int
) -> None:
    stream = Stream(offers() if mode in ("mixed", "number") else independent())
    while len(stream.steps) < 16:
        request = stream.request()
        if not request:
            with pytest.raises(ValueError):
                candidate(stream)
            stream.skip()
            continue
        task = candidate(stream)
        data = simulated(stream, task, mode)
        if request.slot.purpose == "language_revision":
            assert set(task.editable) <= request.allowed
            assert len(task.editable) < len(request.targets)
            # A disputed deterministic offer needs fresh review but no model prose.
            assert bool(task.editable) == (mode == "number")
            extra = {
                "unit_id": "unrequested",
                "fields": [{"field": "text", "text": "unexpected"}],
            }
            with pytest.raises(ValueError):
                task.decode({"items": [*data["items"], extra]})
        body = task.decode(data)
        assert json.loads(body) == json.loads(respond(stream, request, mode))
        stream.accept(
            Observation(ordinal=request.slot.ordinal, pin=request.pin, body=body)
        )
        assert not stream.failed
    assert len(stream.records) == count
