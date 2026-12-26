"""Anonymous synthetic R5 ballots. No dispatch, new evidence or prior votes."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from dataclasses import replace
from itertools import product
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from pydantic_core import SchemaValidator, core_schema

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_citation as citation,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_blind import Packet
from game_market_intel.research_reports.quality_pair.experiment_diagnostic import (
    PanelRejection,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CITATION,
    ORDERED,
    project,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    LinkedResponse,
    validate,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import Receipt
from game_market_intel.services.experiment_review import (
    ReviewCall,
    _request_payload,
    matches_protocol,
)

if TYPE_CHECKING:
    import test_experiment_panel_relations as related
    import test_experiment_rounds as rounds
    from test_experiment_panel_compact import _short
    from test_experiment_review import _reply
else:
    from tests.unit import test_experiment_panel_relations as related
    from tests.unit import test_experiment_rounds as rounds
    from tests.unit.test_experiment_panel_compact import _short
    from tests.unit.test_experiment_review import _reply


panel = related.panel
SIDES = ("left", "right")


def _answer(packet: Packet, original: LinkedResponse) -> Row:
    """Build the relation independently from positional labels."""
    data = _short(packet, original)
    focus = LOCALE[packet.assignment.display.language]
    fields = [focus, *(v for v in LOCALE.values() if v != focus)]
    for side in SIDES:
        for item in data[side]:
            groups = ["".join(k + ";" for k in item.pop(field)) for field in fields]
            parts = [*groups, item.pop("support"), item.pop("alignment")]
            item["relation"] = item.pop("code") + ":" + "/".join(parts)
    return data


def _pattern(schema: Row, side: str) -> str:
    entry = schema["$defs"][side + "Entry"]
    props = entry["properties"]
    assert not entry["additionalProperties"]
    assert list(props) == entry["required"]
    assert set(props) == {
        "relation",
        "limits",
        "opposition",
        "points",
        "retained",
        "errors",
        "reason",
    }
    pattern = props["relation"]["pattern"]
    assert isinstance(pattern, str)
    return pattern


def test_both_rounds_two_reviewers_and_arbiter() -> None:
    """Replay synthetic packets only, including the raw empty-side cases."""
    assert CITATION != ORDERED and matches_protocol(CITATION)
    assert citation.fingerprint(citation.template()) == CITATION
    source = rounds.panel("number")
    rules = source.batch.rules.model_copy(update={"review_protocol": CITATION})
    case = source.cases[0]
    plan = case.plan.model_copy(update={"rules": rules})
    batch = source.batch.model_copy(update={"rules": rules})
    roster = replace(source, batch=batch, cases=(replace(case, plan=plan),))
    history: tuple[Receipt, ...] = ()
    for i in range(18):
        ask = roster.advance(history, expected=roster.key, at=roster.opened).next_vote
        assert ask and ask.ordinal == i + 1 and ask.linked
        packet = ask.packet
        value = _request_payload(ask)
        assert value["input"] == project(packet.body)
        assert not value["store"] and not value["background"] and not value["tools"]
        assert value["text"]["format"]["strict"]
        schema = value["text"]["format"]["schema"]
        original = related.linked_answer(packet.body, disagree=i % 3 == 1)
        answer = _answer(packet, original)
        for side in SIDES:
            count = len(answer[side])
            items = schema["properties"][side]
            assert items["minItems"] == items["maxItems"] == count
            assert items["items"]["$ref"] == "#/$defs/" + side + "Entry"
            rx = re.compile(_pattern(schema, side))
            assert all(rx.fullmatch(row["relation"]) for row in answer[side])
            if not count:
                other = "left" if side == "right" else "right"
                bad = {**answer, side: answer[other]}
                with pytest.raises(PanelRejection) as failure:
                    citation.decode(packet.body, bad)
                assert failure.value.rule == "panel_empty_side"
        saved = deepcopy(answer)
        restored = citation.decode(packet.body, answer)
        assert restored == original and saved == answer
        # Simulate only the provider boundary. Keep decoding, attribution,
        # independent validation, cost observation and receipt reconstruction.
        policy = calibrated_cost_policy(synthetic=True).model_copy(
            update={"synthesis_output": value["max_output_tokens"]}
        )
        binding = ModelRequestBinding(
            operation_id=uuid4(),
            stage="synthesis",
            model=policy.model,
            request_sha256=digest(value),
        )
        call = ReviewCall(ask, plan, binding, policy, charges()[-1], ask.key)
        raw = _reply(call)
        raw["id"] = f"resp_synthetic_{i}"
        content = raw["output"][0]["content"][0]
        content["text"] = json.dumps(answer)
        observed = call.observe(raw)
        assert observed.state == "answered" and observed.response == original
        receipt = call.receipt(
            raw, settled_result=observed.key, accounting=digest(["accounting", ask.key])
        )
        context = call.context(observed.remote)
        canonical = packet.seal(plan, original, expected=packet.key, context=context)
        for key, code in (
            ("relation", "panel_location_format"),
            ("points", "panel_schema"),
        ):
            fault = deepcopy(answer)
            present = fault["left"] or fault["right"]
            present[0][key] = True
            content["text"] = json.dumps(fault)
            invalid = call.observe(raw)
            assert invalid.failure and invalid.failure.code == code
            assert invalid.state == "invalid" and not invalid.response
            assert invalid.actual == observed.actual and invalid.bill == observed.bill
        assert receipt.sealed == canonical.key
        history += (Receipt.model_validate_json(receipt.model_dump_json()),)
    done = roster.advance(history, expected=roster.key, at=roster.opened)
    assert not done.next_vote and not done.skipped
    assert [(r.stage, r.language) for r in done.results] == list(
        product(("first_visible", "raw"), LOCALE)
    )
    assert all(r.pair and r.relations for r in done.results)


def test_per_paragraph_citation_and_independent_checks(panel: related.Panel) -> None:
    _, original, other, _ = panel
    data = json.loads(original.body)
    focus = data["language"]
    # A paragraph citing the right source only as opposition cannot satisfy
    # complete support, even with another supporting paragraph in the selection.
    for version in data["left"]:
        version["sections"][-1]["paragraphs"].append(
            dict(
                id=digest(["opposed", version["language"]])[:20],
                text="Synthetic contrary evidence.",
                supporting=[],
                opposing=data["rubric"][0]["supporting"],
            )
        )
    packet = replace(original, body=json.dumps(data))
    value = citation.payload(packet.body)
    view = json.loads(value["input"])
    pattern = _pattern(value["text"]["format"]["schema"], "left")
    answer = _answer(packet, related.linked_answer(packet.body))
    left = answer["left"][0]
    code, tail = left["relation"].split(":")
    groups = tail.split("/")
    assert groups[3:] == ["complete", "stable"]
    versions = {v["language"]: v for v in view["left"]}
    last = [
        versions[lang]["sections"][-1]["paragraphs"][-1]["id"] + ";"
        for lang in (focus, *(k for k in LOCALE if k != focus))
    ]

    def check(bad: Row, expected: str) -> None:
        with pytest.raises(PanelRejection) as error:
            validate(packet, citation.decode(packet.body, bad), linked=True)
        assert error.value.rule == "panel_" + expected

    def reject(parts: list[str], rule: str, *, allowed: bool = False) -> None:
        selection = code + ":" + "/".join(parts)
        assert bool(re.fullmatch(pattern, selection)) == allowed
        bad = deepcopy(answer)
        bad["left"][0]["relation"] = selection
        check(bad, rule)

    for index, opposition in enumerate(last):
        parts = groups.copy()
        parts[index] += opposition
        reject(parts, "citation")
        parts[3] = "partial"
        reject(parts, "points", allowed=True)
        parts[3:] = ["complete", "shift"]
        if index == 0:
            reject(parts, "citation")
        else:
            selection = code + ":" + "/".join(parts)
            assert re.fullmatch(pattern, selection)
            bad = deepcopy(answer)
            bad["left"][0]["relation"] = selection
            validate(packet, citation.decode(packet.body, bad), linked=True)

    first = groups[0]
    right = answer["right"][0]["relation"].split(":")[1].split("/")[0]
    for choice, kind in (
        (first[:-1], "format"),
        (first + first, "repeat"),
        (first[:8] + "99999;", "unknown"),
        (groups[1], "language"),
        (right, "side"),
        (last[0] + first, "order"),
    ):
        reject([choice, *groups[1:]], "location_" + kind)
    reject([*groups[:-2], "absent", "stable"], "presence", allowed=True)
    reject([*groups[:-1], "gap"], "alignment", allowed=True)
    check({**answer, "packet": other.code}, "binding")
    check({**answer, "left": answer["left"][::-1]}, "binding")
    check({**answer, "left": answer["left"][:-1]}, "binding")
    bad = deepcopy(answer)
    bad["left"][0]["opposition"] = "missed_material"
    check(bad, "opposition")
    for key in ("alignment", "en", "code", "support"):
        bad = deepcopy(answer)
        bad["left"][0][key] = "shadow"
        check(bad, "schema")
    bad = deepcopy(answer)
    del bad["left"][0]["relation"]
    check(bad, "missing_field")


def test_exhaustive_six_paragraph_support_projection() -> None:
    """Compare the grammar to a bit-set oracle, not a second regex."""
    supports = ("complete", "partial", "unsupported", "absent", "uncertain")
    alignments = ("stable", "shift", "gap", "uncertain")
    unit: Row = dict(id="Qf000001", supporting=["x"])
    for side, lang, mask in product(SIDES, LOCALE, range(64)):
        ids = [side[0].upper() + "ECT"[i // 2] + f"f00000{i % 2 + 1}" for i in range(6)]
        versions = []
        for i, key in enumerate(LOCALE):
            paragraphs = [
                dict(
                    id=ids[j],
                    supporting=["x"] if mask & (1 << j) else ["y"],
                    opposing=["x"],
                )
                for j in (2 * i, 2 * i + 1)
            ]
            versions.append(dict(language=key, sections=[dict(paragraphs=paragraphs)]))
        doc = {"language": lang, "rubric": [unit], side: versions}
        pattern = citation._pattern(doc, side)
        rule = core_schema.str_schema(pattern=pattern, strict=True)
        validator = SchemaValidator(rule)
        focus = list(LOCALE).index(lang)
        order = (focus, *(i for i in range(3) if i != focus))
        for chosen in range(64):
            groups = [
                "".join(ids[j] + ";" for j in (2 * i, 2 * i + 1) if chosen & (1 << j))
                for i in order
            ]
            prefix = unit["id"] + ":" + "/".join(groups) + "/"
            for support, alignment in product(supports, alignments):
                relevant = 63 if alignment == "stable" else 3 << (2 * focus)
                allowed = support != "complete" or not (chosen & ~mask & relevant)
                text = prefix + support + "/" + alignment
                assert validator.isinstance_python(text) == allowed
