"""Exercise the SC161 protocol without reading any study material or calling a model."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from openai._utils import maybe_transform
from openai._utils._json import openapi_dumps
from openai.types.responses.response_create_params import (
    ResponseCreateParamsNonStreaming,
)

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.quality_pair.claim_revision import finish
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.experiment_candidate import (
    Candidate,
    candidate,
)
from game_market_intel.research_reports.quality_pair.experiment_diagnostic import (
    ReviewRejection,
)
from game_market_intel.research_reports.quality_pair.experiment_field_review import (
    SCOPED_REVIEW,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Request
from game_market_intel.research_reports.quality_pair.experiment_progress import Proposal
from game_market_intel.research_reports.quality_pair.experiment_segments import (
    SEGMENT_REVIEW,
    SegmentPacket,
    bind_segments,
)
from game_market_intel.research_reports.quality_pair.experiment_stream import (
    Observation,
    Stream,
)
from game_market_intel.services.experiment_observation import _validate

if TYPE_CHECKING:
    from test_experiment_field_review import named
    from test_experiment_key_order import _message
    from test_experiment_responses import simulated
    from test_experiment_stream import independent, offers
else:
    from tests.unit.test_experiment_field_review import named
    from tests.unit.test_experiment_key_order import _message
    from tests.unit.test_experiment_responses import simulated
    from tests.unit.test_experiment_stream import independent, offers


def _proposal(stream: Stream, task: Candidate) -> Proposal:
    req = task.request
    op = uuid4()
    slot = req.slot.ordinal + 7
    saved = Request.research(task.packet, op, slot)
    sent = json.loads(
        openapi_dumps(maybe_transform(saved.envelope, ResponseCreateParamsNonStreaming))
    )
    assert sent == saved.envelope
    assert "baseline" not in sent["input"]
    item = Proposal(op, stream.inputs.spec.sample, slot, slot, req.pin, saved, task)
    item.check(calibrated_cost_policy())
    return item


def _adapt(task: Candidate, original: Row) -> Row:
    wire = task.packet.wire
    fmt = wire["text"]["format"]
    assert fmt["name"] == "SegmentJudgments" and fmt["strict"]
    payload = json.loads(wire["input"])
    result = deepcopy(original)
    seen = set()
    for group, vote in zip(payload["segments"], result["decisions"], strict=True):
        assert group["unit_id"] == vote["unit_id"]
        labels = []
        for item, check in zip(group["checks"], vote["checked"], strict=True):
            assert item["role"] == check["role"]
            assert item["evidence"] == check["evidence"]
            if "excerpt" in check:
                source = payload["sources"][item["evidence"]]
                assert source["statement"] == check["excerpt"]
            assert item["id"] not in seen
            seen.add(item["id"])
            labels.append(item["id"])
        vote["checked"] = labels
    items = fmt["schema"]["properties"]["decisions"]["items"]
    variants = items.get("anyOf", [items])
    for row, variant in zip(result["decisions"], variants, strict=True):
        props = variant["properties"]
        assert props["unit_id"]["enum"] == [row["unit_id"]]
        checked = props["checked"]
        assert checked["minItems"] == checked["maxItems"] == len(row["checked"])
        assert checked["items"]["enum"] == row["checked"]
    return result


def test_unlocatable_citation_is_still_invalid_and_not_repaired() -> None:
    stream = Stream(independent())
    previous = candidate(stream, protocol=SCOPED_REVIEW)
    original = simulated(stream, previous, "clean")
    malformed = deepcopy(original)
    malformed["decisions"][0]["checked"][0]["excerpt"] = "unlocatable [fault]"
    value, failure = _validate(
        _proposal(stream, previous), _message(encoded(malformed))
    )
    assert value is None and failure and failure.code == "citation"
    task = candidate(stream, protocol=SEGMENT_REVIEW)
    assert task.request == previous.request
    assert task.packet.fingerprint != previous.packet.fingerprint
    assert task.request.slot.node.reserve == 236644000
    with pytest.raises(ReviewRejection):
        task.decode(malformed)
    incoming = _adapt(task, original)
    proposal = _proposal(stream, task)
    retained = encoded(incoming)
    value, failure = _validate(proposal, _message(retained))
    assert not failure and value and encoded(value) == retained
    assert task.decode(value) == previous.decode(original)
    assert encoded(value) == retained
    assert candidate(stream, protocol=SEGMENT_REVIEW).packet.wire == task.packet.wire
    assert candidate(stream, protocol=SCOPED_REVIEW).packet.wire == previous.packet.wire
    raw = retained.replace('"checked":', '"checked":[],"checked":', 1)
    value, failure = _validate(proposal, _message(raw))
    assert not value and failure and failure.code == "strict_json"


@pytest.mark.parametrize(
    "fault",
    ["missing", "extra", "duplicate", "order", "foreign", "role", "target", "wire"],
)
def test_frozen_bindings_cannot_be_silently_repaired(fault: str) -> None:
    stream = Stream(offers())
    task = candidate(stream, protocol=SEGMENT_REVIEW)
    data = _adapt(task, simulated(stream, task, "clean"))
    votes = {v["unit_id"]: v for v in data["decisions"]}
    labels = votes["clarity"]["checked"]
    assert len(labels) > 1
    if fault == "missing":
        labels.pop()
    elif fault == "extra":
        labels.append("extra")
    elif fault == "duplicate":
        labels[-1] = labels[0]
    elif fault == "order":
        labels.reverse()
    elif fault == "foreign":
        labels[0] = votes["progress"]["checked"][0]
    elif fault == "role":
        labels[0] = dict(id=labels[0], role="contrary")
    elif fault == "target":
        data["decisions"].reverse()
    else:
        payload = json.loads(task.packet.wire["input"])
        payload["segments"][0]["checks"][0]["role"] = "contrary"
        task.packet.wire["input"] = encoded(payload)
    with pytest.raises(ReviewRejection):
        task.decode(data)


@pytest.mark.parametrize("part", ["claims", "subject", "readings", "sources"])
def test_wrong_context_rejected_before_binding(part: str) -> None:
    task = candidate(Stream(offers()), protocol=SCOPED_REVIEW)
    wire = task.packet.wire
    payload = json.loads(wire["input"])
    if part == "sources":
        payload[part]["extra"] = {"statement": "unrelated"}
    else:
        payload[part] = "other"
    wire["input"] = encoded(payload)
    with pytest.raises(ReviewRejection):
        bind_segments(task.request, task.packet)


@pytest.mark.parametrize("mode", ["mixed", "shared"])
def test_dispute_and_content_recheck(mode: str) -> None:
    stream = Stream(offers() if mode == "mixed" else independent())
    end = "adjudication" if mode == "mixed" else "content_recheck"
    while len(stream.steps) < 10:
        req = stream.request()
        if not req:
            stream.skip()
            continue
        old = candidate(stream, protocol=SCOPED_REVIEW)
        task = candidate(stream, protocol=SEGMENT_REVIEW)
        original = simulated(stream, old, mode)
        if req.slot.purpose == "final_review":
            original = named(original)
        if isinstance(task.packet, SegmentPacket):
            data = _adapt(task, original)
            false = replace(task, request=replace(req, pin="0" * 64))
            with pytest.raises(ReviewRejection):
                false.decode(data)
            assert _validate(_proposal(stream, task), _message(encoded(data))) == (
                data,
                None,
            )
        else:
            data = original
        body = task.decode(data)
        assert body == old.decode(original)
        stream.accept(Observation(ordinal=req.slot.ordinal, pin=req.pin, body=body))
        assert not stream.failed
        if req.slot.purpose == end:
            assert isinstance(task.packet, SegmentPacket)
            return
    pytest.fail("Missing required review.")


def test_quality_return_survives_correct_citations() -> None:
    stream = Stream(independent())
    task = candidate(stream, protocol=SEGMENT_REVIEW)
    data = _adapt(task, simulated(stream, task, "shared"))
    result = stream.accept(
        Observation(ordinal=1, pin=task.request.pin, body=task.decode(data))
    )
    assert result.decision == "returned"
    assert stream.first and stream.first.issues


def test_full_three_language_roundtrip_keeps_frozen_grades_and_dependencies() -> None:
    stream = Stream(offers())
    while len(stream.steps) < 16:
        req = stream.request()
        if not req:
            stream.skip()
            continue
        task = candidate(stream, protocol=SEGMENT_REVIEW)
        old = candidate(stream, protocol=SCOPED_REVIEW)
        original = simulated(stream, old, "clean")
        purpose = req.slot.purpose
        if purpose == "final_review":
            original = named(original)
            for vote in original["decisions"]:
                if vote["unit_id"] in ("clarity", "progress"):
                    vote["fields"]["rationale"]["meaning"] = "changed"
        elif purpose == "language_revision":
            for item in original["items"]:
                if item["unit_id"] == "progress":
                    for field in item["fields"]:
                        if field["field"] == "rationale":
                            field["text"] += " Revised."
        elif purpose == "language_recheck":
            assert task.scope and task.scope.selected.targets == ("progress",)
            current = named(original)["decisions"]
            vote = next(v for v in current if v["unit_id"] == "progress")
            vote["fields"] = {"rationale": vote["fields"]["rationale"]}
            for c in vote["checked"]:
                del c["excerpt"]
            original = {"decisions": [vote]}
        if isinstance(task.packet, SegmentPacket):
            data = _adapt(task, original)
            proposal = _proposal(stream, task)
            value, failure = _validate(proposal, _message(encoded(data)))
            assert value == data and not failure
        else:
            assert task.packet.wire == old.packet.wire
            data = original
        body = task.decode(data)
        assert body == old.decode(original)
        stream.accept(Observation(ordinal=req.slot.ordinal, pin=req.pin, body=body))
        assert not stream.failed
    assert len(stream.finals) == len(stream.fixes) == 3
    outcome = finish(
        stream.inputs.canonical,
        stream.shared,
        tuple(stream.finals),
        corrections=tuple(stream.fixes),
    ).automatic
    assert outcome and outcome.locations["clarity"]["action"] == "exclude"
    assert outcome.locations["next"]["action"] == "exclude"
