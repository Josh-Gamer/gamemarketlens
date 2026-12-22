"""The field-only revision preserves the exact legacy review semantics."""

from __future__ import annotations

from copy import deepcopy
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_candidate import (
    candidate,
)
from game_market_intel.research_reports.quality_pair.experiment_diagnostic import (
    ReviewRejection,
)
from game_market_intel.research_reports.quality_pair.experiment_field_review import (
    PROTOCOL,
)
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
