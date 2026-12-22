"""SC146 changes only named grade order. Exercise the offline SDK and actual gates."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from openai._utils import maybe_transform
from openai._utils._json import openapi_dumps
from openai.types.responses.response_create_params import (
    ResponseCreateParamsNonStreaming,
)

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
    KEY_ORDER,
    PROTOCOL,
    FieldPacket,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Request
from game_market_intel.research_reports.quality_pair.experiment_progress import Proposal
from game_market_intel.research_reports.quality_pair.experiment_stream import (
    Observation,
    Stream,
)
from game_market_intel.services.experiment_observation import _validate

if TYPE_CHECKING:
    from test_experiment_field_review import named
    from test_experiment_responses import simulated
    from test_experiment_stream import offers
else:
    from tests.unit.test_experiment_field_review import named
    from tests.unit.test_experiment_responses import simulated
    from tests.unit.test_experiment_stream import offers


def _proposal(stream: Stream, task: Candidate, previous: Candidate) -> Proposal:
    packet, req = task.packet, task.request
    assert isinstance(packet, FieldPacket)
    assert packet.wire == previous.packet.wire | {
        "instructions": packet.wire["instructions"]
    }
    assert packet.fingerprint != previous.packet.fingerprint
    slot = req.slot.ordinal + 7
    operation = uuid4()
    original = Request.research(packet, operation, slot)
    saved = Request.model_validate_json(original.model_dump_json())
    transformed = maybe_transform(saved.envelope, ResponseCreateParamsNonStreaming)
    sent = json.loads(openapi_dumps(transformed))
    assert sent == saved.envelope
    assert sha256(sent["instructions"].encode()).hexdigest() == KEY_ORDER
    assert json.loads(sent["input"])["targets"] == list(req.targets)
    fmt = sent["text"]["format"]
    assert fmt["strict"] is True and fmt["name"] == "FieldJudgments"
    schema = fmt["schema"]
    decisions = schema["properties"]["decisions"]
    assert decisions["minItems"] == decisions["maxItems"] == len(req.targets)
    groups = {}
    variants = decisions["items"]
    for ref in variants.get("anyOf", [variants]):
        props = schema["$defs"][ref["$ref"].split("/")[-1]]["properties"]
        fields = props["fields"]
        assert fields["additionalProperties"] is False
        assert list(fields["properties"]) == fields["required"]
        for unit in props["unit_id"]["enum"]:
            assert unit not in groups
            groups[unit] = fields["required"]
    assert groups == {
        k: [f.field for f in req.graph.index[k].fields] for k in req.targets
    }
    sample = stream.inputs.spec.sample
    return Proposal(operation, sample, slot, slot, req.pin, saved, task)


def _message(text: str) -> Row:
    return dict(
        status="completed",
        output=[
            dict(
                type="message",
                status="completed",
                content=[dict(type="output_text", text=text)],
            )
        ],
    )


def _negative_cases(proposal: Proposal, data: Row) -> None:
    def reject(text: str, rule: str) -> None:
        parsed, failure = _validate(proposal, _message(text))
        assert parsed is None and failure and failure.code == rule

    # Deliberately repeat an identical key/value pair. A dict conversion would
    # silently lose it, including when the repeated key is inside one grade.
    raw = encoded(data)
    first = data["decisions"][0]["fields"]
    field = next(iter(first))
    for key, value in ((field, first[field]), ("meaning", "kept")):
        pair = f"{encoded(key)}:{encoded(value)}"
        assert pair in raw
        reject(raw.replace(pair, pair + "," + pair, 1), "strict_json")
    for fault, code in (
        ("missing", "fields"),
        ("extra", "fields"),
        ("rename", "fields"),
        ("nested", "fields"),
        ("type", "fields"),
        ("grade", "schema"),
        ("boolean", "schema"),
        ("target", "targets"),
        ("sequence", "targets"),
        ("checked_order", "references"),
        ("reference", "references"),
        ("excerpt", "citation"),
    ):
        changed = deepcopy(data)
        votes = changed["decisions"]
        vote = next(v for v in votes if v["unit_id"] == "progress")
        fields = vote["fields"]
        grade = fields["rationale"]
        if fault == "missing":
            del fields["rationale"]
        elif fault == "extra":
            fields["credit"] = grade
        elif fault == "rename":
            fields["other"] = fields.pop("rationale")
        elif fault == "nested":
            grade["field"] = "rationale"
        elif fault == "type":
            fields["rationale"] = [grade]
        elif fault == "grade":
            grade["meaning"] = "unknown"
        elif fault == "boolean":
            vote["shared_objection"] = 1
        elif fault == "target":
            votes[1]["unit_id"] = votes[0]["unit_id"]
        elif fault == "sequence":
            votes.reverse()
        elif fault == "checked_order":
            assert len(vote["checked"]) > 1
            vote["checked"].reverse()
        elif fault == "reference":
            vote["checked"][0]["evidence"] = "another"
        else:
            vote["checked"][0]["excerpt"] = "not a cited span"
        reject(encoded(changed), code)


@pytest.mark.parametrize("mode", ["clean", "repair", "mixed"])
def test_key_order_preserves_review_and_recheck_results(mode: str) -> None:
    inputs = offers()
    legacy, stream = Stream(inputs), Stream(inputs)
    seen = set()
    while len(stream.steps) < 16:
        req = stream.request()
        if req is None:
            stream.skip()
            legacy.skip()
            continue
        old = candidate(legacy, protocol=PROTOCOL)
        task = candidate(stream, protocol=KEY_ORDER)
        slot = req.slot
        data = simulated(legacy, old, "mixed" if mode == "mixed" else "clean")
        if slot.purpose in ("final_review", "language_recheck"):
            seen.add((slot.purpose, slot.language))
            proposal = _proposal(stream, task, old)
            data = named(data)
            if mode == "repair" and slot.purpose == "final_review":
                # Give a single field a distinct, valid grade. This must route
                # each language to its own correction and preserve the field ID.
                vote = next(v for v in data["decisions"] if v["unit_id"] == "progress")
                vote["fields"]["rationale"]["meaning"] = "changed"
            permuted = deepcopy(data)
            for vote in permuted["decisions"]:
                vote["fields"] = dict(reversed(vote["fields"].items()))
            raw = encoded(permuted)
            assert permuted == data and raw != encoded(data)
            with pytest.raises(ReviewRejection, match="order"):
                old.decode(permuted)
            with pytest.raises(ValueError, match="original request"):
                _validate(replace(proposal, parser=old), _message(raw))
            parsed, failure = _validate(proposal, _message(raw))
            assert failure is None and parsed is not None and encoded(parsed) == raw
            body = task.decode(parsed)
            assert encoded(parsed) == raw and body == task.decode(data)
            if mode == "repair":
                _negative_cases(proposal, parsed)
        else:
            assert task.packet.wire == old.packet.wire
            body = task.decode(data)
        expected = old.decode(data)
        assert body == expected and old.request.pin == req.pin
        row = Observation(ordinal=slot.ordinal, pin=req.pin, body=body)
        result = stream.accept(row)
        assert result == legacy.accept(row.model_copy(update={"body": expected}))
        assert not stream.failed
        if mode == "repair" and slot.purpose == "final_review":
            assert result.decision == "returned"
        if slot.purpose == "language_recheck":
            assert result.decision == "usable"
    assert stream.finals == legacy.finals and stream.fixes == legacy.fixes
    assert stream.ruling == legacy.ruling
    if mode == "repair":
        assert seen == {
            (purpose, language)
            for purpose in ("final_review", "language_recheck")
            for language in ("en", "zh-CN", "zh-TW")
        }
        assert len(stream.fixes) == 3
    if mode == "mixed":
        assert stream.ruling is not None
