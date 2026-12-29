"""Offline keyed ballots. Capture the SDK request using the isolated mock only."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import patch
from uuid import UUID, uuid4

import pytest

from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_blocks as blocks,
)
from game_market_intel.research_reports.quality_pair import (
    experiment_review_wire as light,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_diagnostic import (
    PanelRejection,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.research_reports.quality_pair.experiment_review_wire import (
    VERSION,
    ReviewWire,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import Request
from game_market_intel.research_reports.quality_pair.experiment_scoring import Stage
from game_market_intel.research_reports.report_language import ReportLanguage

if TYPE_CHECKING:
    import test_experiment_panel_citation_equivalence as samples
    from test_experiment_panel_blocks import _accept, _adapt
    from test_experiment_panel_bytes import _COST, _sdk_body
    from test_experiment_panel_choice import from_citation
    from test_experiment_panel_citation import _answer
    from test_experiment_panel_compact import _seal
else:
    from tests.unit import test_experiment_panel_citation_equivalence as samples
    from tests.unit.test_experiment_panel_blocks import _accept, _adapt
    from tests.unit.test_experiment_panel_bytes import _COST, _sdk_body
    from tests.unit.test_experiment_panel_choice import from_citation
    from tests.unit.test_experiment_panel_citation import _answer
    from tests.unit.test_experiment_panel_compact import _seal

game = samples.game


def _ask(
    game: samples._Game,
    target: ReportLanguage = "en",
    stage: Stage = "first_visible",
    reader: int = 0,
    *,
    empty: bool = False,
) -> Request:
    packet = samples._packet(game, target, stage, reader, empty=empty)
    ordinal = (10 if stage == "raw" else 1) + 3 * tuple(LOCALE).index(target) + reader
    return Request(
        game.inputs.spec.sample,
        ordinal,
        digest([[game.plan.key, target, stage, empty], reader]),
        packet,
        digest(["previous", ordinal]),
        CHOICE,
        blocks=True,
    )


@pytest.mark.parametrize("target", tuple(LOCALE))
@pytest.mark.parametrize("stage", ("first_visible", "raw"))
def test_sdk_input_and_original_ballot(
    game: samples._Game, target: ReportLanguage, stage: Stage
) -> None:
    for reader in range(3):
        ask = _ask(game, target, stage, reader, empty=stage == "raw" and reader == 1)
        op = uuid4()
        wire = ReviewWire.build(ask, op, synthetic=_COST.synthetic)
        envelope = wire.envelope
        actual = _sdk_body(envelope)
        assert wire.body == actual
        assert (wire.request, wire.operation, wire.version) == (ask.key, op, VERSION)
        assert wire == ReviewWire.build(ask, op, synthetic=True)
        assert _COST.reserve("synthesis") == charges()[-1] == 255076000
        assert envelope["max_output_tokens"] == _COST.synthesis_output
        assert envelope["store"] is envelope["background"] is False
        assert envelope["tools"] == [] and envelope["tool_choice"] == "none"
        assert not blind_wire.citation_request(envelope)
        assert ask.nonce.encode() not in actual
        assert ask.packet.assignment.display.reviewer.encode() not in actual
        assert wire.commitment not in repr(wire)
        form = envelope["text"]["format"]
        assert form["name"] == "BoundLocationsV2" and form["strict"] is True
        schema = form["schema"]
        assert set(schema["$defs"]) == {"counter"}
        packet = replace(ask.packet, body=wire.received(ask, op, actual))
        assert packet == ask.packet
        original = samples._assessment(packet, reader)
        value = _adapt(from_citation(_answer(packet, original)))
        assert _accept(envelope, value)
        reply = wire.decode(ask, op, actual, encoded(value))
        assert reply == original == blocks.decode(packet.body, value)
        assert _seal(game.plan, packet, reply) == _seal(game.plan, packet, original)
        metadata = envelope.pop("metadata")
        assert metadata == {
            "gml_operation_id": str(op),
            "gml_stage": "synthesis",
            "gml_request_sha256": digest(envelope),
        }
        assert "metadata" in wire.envelope


def test_no_implicit_activation_or_previous_protocol(game: samples._Game) -> None:
    ask = _ask(game)
    op = uuid4()
    with pytest.raises(PermissionError, match="Synthetic review only"):
        ReviewWire.build(ask, op)
    with pytest.raises(PermissionError, match="Synthetic review only"):
        ReviewWire.build(ask, op, synthetic=False)
    # The original logical key alone cannot tell these transport versions apart.
    legacy = replace(ask, blocks=False, inline=True)
    assert legacy.key == ask.key
    for request, operation in (
        (legacy, op),
        (replace(ask, blocks=False), op),
        (ask, UUID(int=0)),
        (replace(ask, packet=replace(ask.packet, units=ask.packet.units[::-1])), op),
    ):
        with pytest.raises(PanelRejection) as error:
            ReviewWire.build(request, operation, synthetic=True)
        assert error.value.rule == "panel_binding"


def test_ticket_operation_and_recovery_binding(game: samples._Game) -> None:
    ask = _ask(game)
    op = uuid4()
    wire = ReviewWire.build(ask, op, synthetic=True)
    other = replace(ask, previous=digest("another ticket"))
    replay = ReviewWire.build(other, op, synthetic=True)
    assert replay.body == wire.body and replay.commitment != wire.commitment
    for saved, expected, operation in (
        (wire, other, op),
        (wire, ask, uuid4()),
        (replace(wire, request=other.key), ask, op),
        (replace(wire, commitment=replay.commitment), ask, op),
        (replace(wire, version="ChoiceResponse"), ask, op),
        (replace(wire, body=b"{}"), ask, op),
    ):
        with pytest.raises(PanelRejection) as error:
            saved.decode(expected, operation, wire.body, "{}")
        assert error.value.rule == "panel_binding"
    # Reordering keys does not change the canonical metadata hash or byte count.
    swapped = wire.envelope
    props = swapped["text"]["format"]["schema"]["properties"]["left"]["properties"]
    key = next(iter(props))
    props[key] = props.pop(key)
    assert digest(swapped) == digest(wire.envelope)
    changed = _sdk_body(swapped)
    assert len(changed) == len(wire.body) and changed != wire.body
    with pytest.raises(blind_wire.BlindWireError) as failure:
        wire.received(ask, op, changed)
    assert failure.value.code == "sdk_body"


def test_strict_parser_and_independent_citation_check(game: samples._Game) -> None:
    ask = _ask(game)
    op = uuid4()
    wire = ReviewWire.build(ask, op, synthetic=True)
    source = samples._assessment(ask.packet, 0)
    value = _adapt(from_citation(_answer(ask.packet, source)))
    text = encoded(value)
    duplicate = text.replace('"reason":', '"reason":"second","reason":', 1)
    for raw in (duplicate, '{"x":NaN}', text[:-1], "[]", " " * 1048577):
        with pytest.raises(PanelRejection) as error:
            wire.decode(ask, op, wire.body, raw)
        assert error.value.rule == "panel_json"
    entries: Row = value["left"]
    first = next(iter(entries))
    changed = {**value, "left": dict(reversed(entries.items()))}
    with pytest.raises(PanelRejection) as error:
        wire.decode(ask, op, wire.body, encoded(changed))
    assert error.value.rule == "panel_criterion_order"
    # The second selected paragraph contradicts the first. The fixed schema
    # permits the structure, but the original support rule must still reject it.
    item = entries[first]
    entries[first] = {
        "full": item["some"],
        "siblings": item["siblings"].replace("/stable", "/shift"),
        "assessment": item["assessment"].replace("partial/", "complete/"),
        "reason": item["reason"],
    }
    assert _accept(wire.envelope, value)
    with pytest.raises(PanelRejection) as error:
        wire.decode(ask, op, wire.body, encoded(value))
    assert error.value.rule == "panel_citation_target"


def test_body_limit_includes_metadata(game: samples._Game) -> None:
    ask = _ask(game)
    op = uuid4()
    doc = json.loads(ask.packet.body)
    size = len(ReviewWire.build(ask, op, synthetic=True).body)
    doc["subject"] += "x" * (blind_wire.MAX_BLIND_BYTES - size)
    exact = replace(ask, packet=replace(ask.packet, body=encoded(doc)))
    wire = ReviewWire.build(exact, op, synthetic=True)
    body = _sdk_body(wire.envelope)
    wire.check(exact, op, body)
    assert len(body) == blind_wire.MAX_BLIND_BYTES
    doc["subject"] += "x"
    large = replace(ask, packet=replace(ask.packet, body=encoded(doc)))
    too_long = _sdk_body(_bound(light._payload(large), op))
    assert len(too_long) == len(body) + 1
    with pytest.raises(blind_wire.BlindWireError) as error:
        ReviewWire.build(large, op, synthetic=True)
    assert error.value.code == "request_size" and error.value.size == len(too_long)
    with pytest.raises(blind_wire.BlindWireError) as error:
        wire.check(exact, op, too_long)
    assert error.value.code == "request_size" and error.value.size == len(too_long)


def _bound(payload: Row, op: UUID) -> Row:
    return {
        **payload,
        "metadata": {
            "gml_operation_id": str(op),
            "gml_stage": "synthesis",
            "gml_request_sha256": digest(payload),
        },
    }


@pytest.mark.parametrize("reader", (0, 2))
def test_light_cost_uses_full_sdk_bytes(game: samples._Game, reader: int) -> None:
    ask = _ask(game, "zh-TW", "raw", reader)
    op = uuid4()
    size = len(ReviewWire.build(ask, op, synthetic=True).body)
    doc = json.loads(ask.packet.body)
    doc["subject"] += "例" + "x" * (262_143 - size - 3)
    large = replace(ask, packet=replace(ask.packet, body=encoded(doc)))
    wire = ReviewWire.build(large, op, synthetic=True)
    actual = _sdk_body(wire.envelope)
    assert len(actual) == 262_143 < _COST.request_bytes
    assert len(json.dumps(wire.envelope, ensure_ascii=True)) > _COST.request_bytes
    with pytest.raises(ResearchCostUnavailable):
        _COST.check_blind_request(wire.envelope)
    wire.check(large, op, actual)
    exact = _COST.model_copy(update={"request_bytes": len(actual)})
    with patch.object(light, "calibrated_cost_policy", return_value=exact):
        wire.check(large, op, actual)
    for policy in (
        _COST.model_copy(update={"request_bytes": len(actual) - 1}),
        _COST.model_copy(update={"synthetic": False}),
    ):
        with patch.object(light, "calibrated_cost_policy", return_value=policy):
            with pytest.raises(ResearchCostUnavailable):
                wire.check(large, op, actual)
    wrong = tuple(n + 1 for n in charges())
    with patch.object(light, "charges", return_value=wrong):
        with pytest.raises(ResearchCostUnavailable):
            ReviewWire.build(large, op, synthetic=True)


def test_native_and_light_are_separately_bound(game: samples._Game) -> None:
    ask = _ask(game, "zh-CN", "first_visible", 2)
    op = uuid4()
    wire = ReviewWire.build(ask, op, synthetic=True)
    payload = blocks.payload(ask.packet.body)
    native = _bound(payload, op)
    assert blind_wire.citation_request(native)
    _COST.check_blind_request(native)
    wire.verify_envelope(ask, native)
    for invalid in (
        wire.envelope,
        _bound(payload, uuid4()),
        _bound({**payload, "input": payload["input"] + " "}, op),
        _bound({**payload, "text": wire.envelope["text"]}, op),
    ):
        with pytest.raises(PanelRejection) as error:
            wire.verify_envelope(ask, invalid)
        assert error.value.rule == "panel_binding"
    # An upstream error may be rehashed correctly. Verify from source positions.
    data = json.loads(wire.envelope["input"])
    data["rubric"][0]["id"] += "99"
    with patch.object(light, "_project", return_value=(data, {})):
        with pytest.raises(PanelRejection) as error:
            ReviewWire.build(ask, op, synthetic=True)
        assert error.value.rule == "panel_binding"
    for field, value in (
        ("gml_operation_id", str(uuid4())),
        ("gml_stage", "extraction"),
        ("gml_request_sha256", digest(payload)),
    ):
        changed = wire.envelope
        changed["metadata"][field] = value
        wrong = _sdk_body(changed)
        with patch.object(blind_wire, "request_body", return_value=wrong):
            with pytest.raises(PanelRejection) as error:
                ReviewWire.build(ask, op, synthetic=True)
            assert error.value.rule == "panel_binding"
