"""The field-only revision preserves the exact legacy review semantics."""

from __future__ import annotations

import json
from copy import deepcopy
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from openai._utils import maybe_transform
from openai._utils._json import openapi_dumps
from openai.types.responses.response_create_params import (
    ResponseCreateParamsNonStreaming,
)

from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_candidate import (
    candidate,
)
from game_market_intel.research_reports.quality_pair.experiment_diagnostic import (
    ReviewRejection,
)
from game_market_intel.research_reports.quality_pair.experiment_field_review import (
    PROTOCOL,
    FieldPacket,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Request
from game_market_intel.research_reports.quality_pair.experiment_stream import (
    Observation,
    Stream,
)

if TYPE_CHECKING:
    from test_experiment_responses import simulated
    from test_experiment_stream import independent, offers
else:
    from tests.unit.test_experiment_responses import simulated
    from tests.unit.test_experiment_stream import independent, offers


def named(data: Row) -> Row:
    result = deepcopy(data)
    for vote in result["decisions"]:
        vote["fields"] = {f.pop("field"): f for f in vote["fields"]}
    return result


def test_echoed_key_order_is_a_reversible_diagnostic_only() -> None:
    stream = Stream(offers())
    while len(stream.steps) < 4:
        if stream.request() is None:
            stream.skip()
            continue
        task = candidate(stream, protocol=PROTOCOL)
        req = task.request
        body = task.decode(simulated(stream, task, "clean"))
        stream.accept(Observation(ordinal=req.slot.ordinal, pin=req.pin, body=body))

    task = candidate(stream, protocol=PROTOCOL)
    packet = task.packet
    assert isinstance(packet, FieldPacket) and task.request.slot.language == "en"
    original = named(simulated(stream, task, "clean"))
    schema = packet.wire["text"]["format"]["schema"]
    echoed = deepcopy(schema)
    for name, variant in echoed["$defs"].items():
        if name.startswith("Verdict"):
            fields = variant["properties"]["fields"]
            fields["properties"] = dict(sorted(fields["properties"].items()))
    reordered = deepcopy(original)
    for vote in reordered["decisions"]:
        vote["fields"] = dict(sorted(vote["fields"].items()))
    before = json.dumps(reordered)
    assert original == reordered and json.dumps(original) != before
    with pytest.raises(ReviewRejection, match="order"):
        task.decode(reordered)
    projected = packet.project_key_order(reordered, echoed_schema=echoed)
    assert json.dumps(projected) == json.dumps(original)
    assert json.dumps(reordered) == before
    with pytest.raises(ValueError, match="No field rejection"):
        packet.project_key_order(original, echoed_schema=echoed)
    with pytest.raises(ReviewRejection, match="envelope"):
        packet.project_key_order(reordered, echoed_schema={})
    for key in ("unit_id", "fields"):
        broken = deepcopy(reordered)
        broken["decisions"][0][key] = "wrong"
        with pytest.raises(ReviewRejection):
            packet.project_key_order(broken, echoed_schema=echoed)
    for change in ("missing", "extra", "wrong", "nested", "grade", "evidence"):
        broken = deepcopy(reordered)
        item = broken["decisions"][0]
        grades = item["fields"]
        first = next(iter(grades))
        if change == "missing":
            del grades[first]
        if change == "extra":
            grades["credit"] = grades[first]
        if change == "wrong":
            grades["new"] = grades.pop(first)
        if change == "nested":
            grades[first]["field"] = first
        if change == "grade":
            grades[first]["meaning"] = "unknown"
        if change == "evidence":
            item["checked"][0]["excerpt"] = "unbound evidence"
        with pytest.raises(ValueError):
            task.decode(packet.project_key_order(broken, echoed_schema=echoed))
    expected = task.decode(original)
    assert task.decode(projected) == expected
    # Includes the original graph, version, text hashes and citation bindings.
    observation = Observation(ordinal=5, pin=task.request.pin, body=expected)
    stream.accept(observation)
    assert not stream.failed and stream.finals

    # Journal round trip and the installed SDK. No network or provider input.
    operation = uuid4()
    request = Request.research(packet, operation, 12)
    saved = Request.model_validate_json(request.model_dump_json())
    transformed = maybe_transform(saved.envelope, ResponseCreateParamsNonStreaming)
    outbound = json.loads(openapi_dumps(transformed))["text"]["format"]["schema"]
    assert json.dumps(outbound) == json.dumps(schema) != json.dumps(echoed)


@pytest.mark.parametrize("mode", ["clean", "mixed", "number", "shared"])
def test_language_only_revision_matches_all_original_decisions(mode: str) -> None:
    stream = Stream(offers() if mode in ("mixed", "number") else independent())
    seen = set()
    with pytest.raises(ValueError, match="contract"):
        candidate(stream, protocol="0" * 64)
    while len(stream.steps) < 16:
        req = stream.request()
        if req is None:
            stream.skip()
            continue
        old = candidate(stream)
        task = candidate(stream, protocol=PROTOCOL)
        data = simulated(stream, old, mode)
        prior = old.decode(data)
        if req.slot.purpose not in ("final_review", "language_recheck"):
            assert old.packet.wire == task.packet.wire
        else:
            seen.add((req.slot.purpose, req.slot.language))
            assert old.packet.wire["input"] == task.packet.wire["input"]
            assert (
                old.packet.wire
                | {k: task.packet.wire[k] for k in ("instructions", "text")}
                == task.packet.wire
            )
            assert old.packet.fingerprint != task.packet.fingerprint
            fmt = task.packet.wire["text"]["format"]
            assert fmt["name"] == "FieldJudgments" and fmt["strict"] is True
            schema = fmt["schema"]
            inventory = schema["properties"]["decisions"]
            assert inventory["minItems"] == inventory["maxItems"] == len(req.targets)
            variants = inventory["items"]
            definitions = schema["$defs"]
            groups = {}
            for ref in variants.get("anyOf", [variants]):
                properties = definitions[ref["$ref"].split("/")[-1]]["properties"]
                fields = properties["fields"]
                assert fields["additionalProperties"] is False
                assert list(fields["properties"]) == fields["required"]
                for key in properties["unit_id"]["enum"]:
                    assert key not in groups
                    groups[key] = fields["required"]
            assert groups == {
                u: [f.field for f in req.graph.index[u].fields] for u in req.targets
            }
            with pytest.raises(ReviewRejection):
                task.decode(data)
            data = named(data)
            broken = deepcopy(data)
            for vote in broken["decisions"]:
                fields = vote["fields"]
                fields["credit"] = next(iter(fields.values()))
            with pytest.raises(ReviewRejection, match="count"):
                task.decode(broken)
            broken = deepcopy(data)
            vote = broken["decisions"][0]
            fields = vote["fields"]
            fields["unrelated"] = fields.pop(next(iter(fields)))
            with pytest.raises(ReviewRejection, match="order"):
                task.decode(broken)
            corrupted = deepcopy(data)
            corrupted["decisions"][0]["checked"][0]["excerpt"] = "unbound evidence"
            with pytest.raises(ReviewRejection, match="Evidence"):
                task.decode(corrupted)
        body = task.decode(data)
        assert body == prior
        stream.accept(Observation(ordinal=req.slot.ordinal, pin=req.pin, body=body))
        assert not stream.failed
    assert {("final_review", lang) for lang in ("en", "zh-CN", "zh-TW")} <= seen
    if mode in ("number", "mixed"):
        assert any(p == "language_recheck" for p, _ in seen)
