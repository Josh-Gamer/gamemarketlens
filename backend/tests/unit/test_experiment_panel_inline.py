"""Order-sensitive R6 representation checks on synthetic packets only."""

from __future__ import annotations

import json
from collections import Counter
from hashlib import sha256
from typing import TYPE_CHECKING, Any, get_args

import pytest

from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_choice as r6,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    _project,
)
from game_market_intel.research_reports.quality_pair.experiment_scoring import Stage
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.services import experiment_panel_preflight as preflight

if TYPE_CHECKING:
    import test_experiment_panel_bytes as wire
    import test_experiment_panel_citation_equivalence as samples
else:
    from tests.unit import test_experiment_panel_bytes as wire
    from tests.unit import test_experiment_panel_citation_equivalence as samples


game = samples.game


def _ordered(schema: Row) -> object:
    """All paths, including repeated references. Preserve every key and value."""
    refs = {"#/$defs/" + name: value for name, value in schema["$defs"].items()}

    def walk(node: Any) -> object:
        if isinstance(node, list):
            return [walk(v) for v in node]
        if isinstance(node, dict):
            if "$ref" in node:
                assert list(node) == ["$ref"]
                return walk(refs[node["$ref"]])
            return tuple((k, walk(v)) for k, v in node.items() if k != "$defs")
        return type(node), node

    return walk(schema)


def _check(body: str, *, oversized: bool = False) -> None:
    old = r6.payload(body)
    fresh = r6.payload(body, inline=True)
    before = old["text"]["format"]["schema"]
    after = fresh["text"]["format"]["schema"]
    assert _ordered(before) == _ordered(after)
    # Count direct edges in the serialized output, including shared subgraphs.
    uses: Counter[str] = Counter()

    def count(entries: Row) -> Row:
        if "$ref" in entries:
            uses[entries["$ref"]] += 1
        return entries

    json.loads(json.dumps(after), object_hook=count)
    assert set(uses) == {"#/$defs/" + k for k in after["$defs"]}
    assert min(uses.values()) >= 2
    for arm in ("left", "right"):
        items = after["properties"][arm].get("properties", {})
        assert all("$ref" not in v for v in items.values())
    assert len(after["$defs"]) < len(before["$defs"])
    envelope = wire._bind(fresh)
    preflight._verify_inline(body, envelope)
    actual = wire._sdk_body(envelope)
    if not oversized:
        wire._compare(envelope, actual)
        return
    assert len(actual) > 524_288
    with pytest.raises(blind_wire.BlindWireError) as denied:
        blind_wire.request_body(envelope)
    assert (denied.value.code, denied.value.size) == ("request_size", len(actual))
    with pytest.raises(ResearchCostUnavailable) as stopped:
        wire._COST.check_blind_request(envelope)
    cause = stopped.value.__cause__
    assert isinstance(cause, blind_wire.BlindWireError)
    assert cause.code == "request_size"
    with pytest.raises(blind_wire.BlindWireError, match="request_size"):
        blind_wire.require_body(actual, actual)


@pytest.mark.parametrize("language", tuple(LOCALE))
@pytest.mark.parametrize("stage", ("first_visible", "raw"))
def test_each_reader_and_ruling_keeps_all_choices(
    game: samples._Game, language: ReportLanguage, stage: Stage
) -> None:
    for reader in range(3):
        for empty in (False, True) if stage == "raw" else (False,):
            packet = samples._packet(game, language, stage, reader, empty=empty)
            _check(packet.body)


def _token(*parts: object) -> str:
    return sha256(repr(parts).encode()).hexdigest()[:20]


def _stress(body: str, passages: int, dense: bool) -> Row:
    data: Row = json.loads(body)
    n = len(data["rubric"])
    pins = [_token("evidence", j) for j in range(n)]
    counter = _token("counter")
    for evidence in data["evidence"]:
        example = evidence["sources"][0]
        evidence["sources"] = [
            dict(example, id=pin, text=f"Synthetic source {j}")
            for j, pin in enumerate([*pins, counter])
        ]
    for unit, pin in zip(data["rubric"], pins, strict=True):
        unit["supporting"] = [pin]
        unit["contrary"] = [counter] if unit["contrary"] else []

    def supports(j: int, h: int, side: str, lang: int) -> bool:
        if dense:
            return sha256(repr((j, h, side, lang)).encode()).digest()[0] < 128
        return h % n in (j, (j + 3) % n)

    for side in ("left", "right"):
        for lang, version in enumerate(data[side]):
            rows = [
                {
                    "id": _token("loc", side, lang, h),
                    "supporting": [
                        pin for j, pin in enumerate(pins) if supports(j, h, side, lang)
                    ],
                    "text": "Synthetic passage. 同一段落。",
                    "credit": "Synthetic",
                    "details": [],
                    "opposing": [counter],
                }
                for h in range(passages)
            ]
            version["sections"] = [{"title": "Section", "paragraphs": rows}]
    return data


@pytest.mark.parametrize("game", [31], indirect=True)
@pytest.mark.parametrize("passages", [32, 48, 64, 128])
@pytest.mark.parametrize("dense", [False, True])
def test_dense_and_sparse_menus_in_both_orders(
    game: samples._Game, passages: int, dense: bool
) -> None:
    packet = samples._packet(game, "zh-CN", "raw", 1, empty=False)
    data = _stress(packet.body, passages, dense)
    for _ in range(2):
        body = encoded(data)
        _, reverse = _project(body)
        assert len(set(reverse.values())) == len(reverse) == 6 * passages + 31
        _check(body, oversized=dense and passages == 128)
        data["left"], data["right"] = data["right"], data["left"]


_PRIVATE = "private-synthetic-canary"
# Missing comparison metrics are checked across the SC172 batch in
# test_experiment_panel_preview, not within a single response schema.
_PACKET_RULES = tuple(
    rule
    for rule in get_args(preflight.PanelSchemaRule.__value__)
    if rule != "schema_metrics_unavailable"
)


def _fault(envelope: Row, rule: str) -> None:
    form = envelope["text"]["format"]
    schema = form["schema"]
    fields = schema["properties"]
    leaf = fields["packet"]
    choices = next(iter(fields["left"]["properties"].values()))["anyOf"]
    first = choices[0]
    match rule:
        case "schema_choices":
            del choices[1:]
        case "schema_choice_object":
            first["type"] = _PRIVATE
        case "schema_choice_empty":
            first["properties"] = {}
        case "schema_choice_head":
            choices[1] = first
        case "schema_choice_shape":
            choices[1]["properties"] = dict(reversed(list(first["properties"].items())))
        case "schema_array_bounds":
            fields["packet"] = {"type": "array", "maxItems": True}
        case "schema_array":
            fields["packet"] = {"type": "array", "minItems": 0, "maxItems": 1}
        case "schema_string":
            leaf["type"] = _PRIVATE
        case "schema_string_length":
            leaf["minLength"] = -1
        case "schema_pattern":
            leaf["pattern"] = [_PRIVATE]
        case "schema_enum":
            leaf["enum"] = [_PRIVATE, _PRIVATE]
        case "schema_root":
            schema["type"] = _PRIVATE
        case "schema_definitions":
            schema["$defs"] = []
        case "schema_depth":
            loop = {"$ref": "#/$defs/cycle"}
            schema["$defs"]["cycle"] = loop
            fields["packet"] = loop
        case "schema_node":
            fields["packet"] = _PRIVATE
        case "schema_anyof":
            schema["anyOf"] = choices
        case "schema_reference":
            fields["packet"] = {"$ref": "#/$defs/" + _PRIVATE}
        case "schema_object":
            schema["additionalProperties"] = True
        case "schema_keywords":
            schema[_PRIVATE] = True
        case "schema_field_order":
            schema["required"].reverse()
        case "schema_field_limit":
            schema["properties"] = {str(i): leaf for i in range(5001)}
            schema["required"] = list(schema["properties"])
        case "schema_enum_limit":
            leaf["enum"] = [str(i) + "x" * 60 for i in range(251)]
        case "schema_inline_unused" | "schema_unused":
            schema["$defs"][_PRIVATE] = {"type": "string"}
        case "schema_name_capacity":
            leaf["enum"] = ["x" * 120001]
        case "schema_enum_capacity":
            leaf["enum"] = [str(i) for i in range(1001)]
        case "schema_definition_order":
            schema["$defs"] = dict(reversed(list(schema["$defs"].items())))
        case "schema_expansion":
            choices.reverse()
        case "schema_inputs":
            envelope["input"] = _PRIVATE
        case "schema_instructions":
            envelope["instructions"] = _PRIVATE
        case "schema_request":
            envelope["model"] = _PRIVATE
        case "schema_binding":
            del envelope["metadata"]
        case "schema_format":
            form["strict"] = False
        case _:
            raise AssertionError("Missing fault injection.")


@pytest.mark.parametrize("rule", _PACKET_RULES)
def test_explicit_rules_and_safe_first_failure(game: samples._Game, rule: str) -> None:
    body = samples._packet(game, "en", "raw", 2, empty=False).body
    envelope = wire._bind(r6.payload(body, inline=True))
    _fault(envelope, rule)
    with pytest.raises(preflight.PanelSchemaError) as denied:
        preflight._contract(body, envelope, choice=True, inline=rule != "schema_unused")
    error = denied.value
    assert error.code == rule
    assert _PRIVATE not in repr(error)
    assert vars(error) == {"code": rule}


def test_ordered_equivalence_and_first_failure(game: samples._Game) -> None:
    body = samples._packet(game, "en", "raw", 2, empty=False).body
    envelope = wire._bind(r6.payload(body, inline=True))
    schema = envelope["text"]["format"]["schema"]
    fields = schema["properties"]["left"]["properties"]
    branch = next(iter(fields.values()))["anyOf"][0]
    branch["properties"] = dict(reversed(list(branch["properties"].items())))
    branch["required"] = list(branch["properties"])
    _fault(envelope, "schema_inputs")
    _fault(envelope, "schema_instructions")
    with pytest.raises(preflight.PanelSchemaError) as drift:
        preflight._verify_inline(body, envelope)
    assert drift.value.code == "schema_expansion"
    _fault(envelope, "schema_reference")
    with pytest.raises(preflight.PanelSchemaError) as invalid:
        preflight._verify_inline(body, envelope)
    assert invalid.value.code == "schema_reference"
    envelope = wire._bind(r6.payload(body, inline=True))
    envelope["text"]["format"]["schema"]["properties"]["packet"]["enum"] = ["x"]
    with pytest.raises(preflight.PanelSchemaError) as value:
        preflight._verify_inline(body, envelope)
    assert value.value.code == "schema_expansion"
