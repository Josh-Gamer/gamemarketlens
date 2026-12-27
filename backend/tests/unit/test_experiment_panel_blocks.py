"""SC171 synthetic ballots. Keep generation, decoding and grading independent."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_blocks as blocks,
)
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_choice as r6,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_blind import Sealed
from game_market_intel.research_reports.quality_pair.experiment_diagnostic import (
    PanelRejection,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    conflict,
    measure,
    pending,
    validate,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import Request
from game_market_intel.research_reports.quality_pair.experiment_scoring import (
    Pair,
    Ruling,
    Stage,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.services.experiment_review import ReviewCall

if TYPE_CHECKING:
    import test_experiment_panel_bytes as wire
    import test_experiment_panel_choice as choices
    import test_experiment_panel_citation_equivalence as samples
    from test_experiment_panel_citation import _answer
    from test_experiment_panel_compact import _seal
    from test_experiment_panel_inline import _stress
    from test_experiment_review import _reply
else:
    from tests.unit import test_experiment_panel_bytes as wire
    from tests.unit import test_experiment_panel_choice as choices
    from tests.unit import test_experiment_panel_citation_equivalence as samples
    from tests.unit.test_experiment_panel_citation import _answer
    from tests.unit.test_experiment_panel_compact import _seal
    from tests.unit.test_experiment_panel_inline import _stress
    from tests.unit.test_experiment_review import _reply

game = samples.game


def _bits(labels: str) -> str:
    """Independent test encoder from explicit full IDs, never an application path."""
    if not labels:
        return ""
    items = labels[:-1].split(";")
    selected = [int(item[8:]) for item in items]
    assert selected == sorted(set(selected))
    tag = items[0][:8]
    assert all(k[:8] == tag for k in items)
    bits = "".join("1" if i in selected else "0" for i in range(1, selected[-1] + 1))
    return tag + ",".join(f"{i + 1}:{bits[i : i + 8]}" for i in range(0, len(bits), 8))


def _adapt(answer: Row) -> Row:
    result = deepcopy(answer)
    for side in ("left", "right"):
        for item in (result[side] or {}).values():
            s = item["siblings"]
            item["siblings"] = "/".join(
                (
                    _bits(s.get("first", s.get("both_first", ""))),
                    _bits(s.get("second", "")),
                    s["alignment"],
                )
            )
    return result


def _accept(value: Row, answer: Row) -> bool:
    schema = value["text"]["format"]["schema"]
    return choices._allowed(schema, answer, schema["$defs"])


def test_frozen_template() -> None:
    template = blocks.template()
    assert blocks.fingerprint(template) == blocks.FORMAT_PIN
    prompt = template.pop("instructions")
    old = r6.template()
    previous = old.pop("instructions")
    assert template == old
    assert "Copy each relevant id" not in prompt and "Use first or second" not in prompt
    assert "For every mode write siblings" in prompt
    assert "Count even unavailable positions" in prompt
    assert "Never omit a relevant paragraph" in prompt
    assert (
        prompt.partition(" Write assessment")[2]
        == previous.partition(" Write assessment")[2]
    )


@pytest.mark.parametrize("target", tuple(LOCALE))
@pytest.mark.parametrize("stage", ("first_visible", "raw"))
def test_both_rounds_and_adjudication(
    game: samples._Game, target: ReportLanguage, stage: Stage
) -> None:
    before: list[Sealed] = []
    after: list[Sealed] = []
    for reader in range(3):
        for empty in (False, True) if stage == "raw" else (False,):
            packet = samples._packet(game, target, stage, reader, empty=empty)
            original = samples._assessment(packet, reader)
            src = choices.from_citation(_answer(packet, original))
            old = r6.payload(packet.body, inline=True)
            current = blocks.payload(packet.body)
            assert current["input"] == old["input"]
            schema = current["text"]["format"]["schema"]
            assert "pattern" in schema["properties"]["reason"]
            assert list(schema["$defs"]) == [
                f"V{i + 1}" for i in range(len(schema["$defs"]))
            ]
            answer = _adapt(src)
            snapshot = encoded(answer)
            assert _accept(old, src) and _accept(current, answer)
            received = blocks.decode(packet.body, answer)
            validate(packet, received, linked=True, detailed=True)
            assert encoded(answer) == snapshot
            assert received == original == r6.decode(packet.body, src)
            expected = _seal(game.plan, packet, original)
            actual = _seal(game.plan, packet, received)
            assert expected == actual
            if not empty:
                before.append(expected)
                after.append(actual)

    results = []
    for votes in (before, after):
        a, b, c = (v.audit for v in votes)
        assert Pair(a, b).needs_ruling(game.plan)
        ruling = Ruling((a.ballot.key, b.ballot.key), c, digest("scope"))
        counts = measure(game.plan, votes)
        assert counts and pending(votes, counts)
        scores = Pair(a, b, ruling, review_pending=True).scores_if_resolved(game.plan)
        assert scores and scores[0].denominator == 2 * len(game.plan.inventory)
        results.append((counts, scores))
    assert results[0] == results[1]


def _review(game: samples._Game, ask: Request, value: Row) -> ReviewCall:
    policy = calibrated_cost_policy(synthetic=True).model_copy(
        update={"synthesis_output": value["max_output_tokens"]}
    )
    binding = ModelRequestBinding(
        operation_id=uuid4(),
        stage="synthesis",
        model=policy.model,
        request_sha256=digest(value),
    )
    return ReviewCall(ask, game.plan, binding, policy, charges()[-1], ask.key)


@pytest.mark.parametrize("target", tuple(LOCALE))
@pytest.mark.parametrize("stage", ("first_visible", "raw"))
def test_omission_controls_through_review_observer(
    game: samples._Game, target: ReportLanguage, stage: Stage
) -> None:
    """Compare controlled choices only. No inference about model omission rates."""
    rules = game.plan.rules.model_copy(update={"review_protocol": CHOICE})
    game = replace(game, plan=game.plan.model_copy(update={"rules": rules}))
    siblings = [lang for lang in LOCALE if lang != target]
    for reader in range(3):
        packet = samples._packet(game, target, stage, reader, empty=False)
        doc = json.loads(packet.body)
        # The sixth item has no target. Exercise either or both sibling gaps.
        missing = siblings if reader == 2 else siblings[reader : reader + 1]
        for side in ("left", "right"):
            for version in doc[side]:
                if version["language"] in missing:
                    version["sections"][5]["paragraphs"] = []
        original = samples._assessment(replace(packet, body=encoded(doc)), reader)
        # Keep every selected ID. Put a qualification at the end of a long
        # paragraph and its counterexample in the next absolute block.
        for side in ("left", "right"):
            for version in doc[side]:
                sections = version["sections"]
                pair = sections[0]["paragraphs"]
                assert pair[1]["supporting"] == doc["rubric"][0]["contrary"]
                pair[0]["text"] = "Synthetic context. " * 64 + pair[0]["text"]
                sections[7]["paragraphs"].append(pair.pop())
        packet = replace(packet, body=encoded(doc))
        side = packet.assignment.candidate
        other = "right" if side == "left" else "left"
        links = original.left_links if side == "left" else original.right_links
        assert links[1].support == "unsupported"
        assert links[1].opposition == "missed_material"
        assert links[2].limits == "lost" and links[3].alignment == "shift"
        assert links[0].support == "partial" and links[5].support == "absent"
        field = LOCALE[siblings[reader % 2]]
        ids = getattr(links[0], field)
        assert len(ids) == 2
        keep = ids[:1] if stage == "first_visible" else ids[1:]
        fewer = links[0].model_copy(update={field: keep})
        omitted = original.model_copy(update={side + "_links": (fewer, *links[1:])})
        full = _seal(game.plan, packet, original)
        short = _seal(game.plan, packet, omitted)
        assert short.key != full.key and short.audit == full.audit
        assert not conflict(full, short)

        src = choices.from_citation(_answer(packet, original))
        less = choices.from_citation(_answer(packet, omitted))
        bad = deepcopy(src)
        key = next(iter(src[side]))
        row = bad[side][key]
        if reader == 0:
            row["siblings"] = src[other][key]["siblings"]
            failure = "panel_location_side"
        elif reader == 1:
            a, b = row["some"][:-1].split(";")
            row["some"] = f"{b};{a};"
            failure = "panel_location_order"
        else:
            del row["siblings"]["both_first"]
            failure = "panel_alignment_stable_gap"
        assert ",9:" in _adapt(src)[side][key]["siblings"]
        start = (10 if stage == "raw" else 1) + 3 * tuple(LOCALE).index(target)
        before = r6.payload(packet.body, inline=True)
        after = blocks.payload(packet.body)
        assert before["input"] == after["input"]
        for block, value in ((False, before), (True, after)):
            ask = Request(
                game.inputs.spec.sample,
                start + reader,
                digest([[game.plan.key, target, stage, False], reader]),
                packet,
                digest(["prior", start + reader, block]),
                CHOICE,
                inline=not block,
                blocks=block,
            )
            call = _review(game, ask, value)
            raw = _reply(call)
            for candidate, expected in ((src, original), (less, omitted), (bad, None)):
                answer = _adapt(candidate) if block else candidate
                assert _accept(value, answer) == (expected is not None)
                raw["id"] = f"resp_fixture_{uuid4().hex}"
                raw["output"][0]["content"][0]["text"] = json.dumps(answer)
                result = call.observe(raw)
                if expected is None:
                    assert result.failure and result.failure.code == failure
                    assert result.state == "invalid" and result.seal_key is None
                else:
                    assert result.state == "answered" and result.response == expected
                    actual = packet.seal(
                        game.plan,
                        expected,
                        expected=packet.key,
                        context=call.context(result.remote),
                    )
                    assert result.seal_key == actual.key


def test_every_eight_position_menu_and_selection() -> None:
    tag = "LC12abcd"
    rows: list[Row] = [{"id": tag + str(n)} for n in range(1, 129)]
    for mask in range(1, 256):
        pattern = "".join(f"(?:{tag}{n + 1};)?" for n in range(8) if mask & (1 << n))
        menu = {"type": "string", "pattern": f"^{pattern}$", "minLength": 1}
        rx = re.compile(blocks._selection(menu))
        assert not rx.fullmatch("")
        for pick in range(1, 256):
            value = tag + "1:" + bin(pick)[:1:-1]
            assert bool(rx.fullmatch(value)) == (pick & mask == pick)
    for chosen in ((8, 9, 16, 17, 48, 83, 125, 128), (128,), (2, 4, 9, 100)):
        menu_ids = "".join(f"{tag}{i};" for i in chosen)
        assert blocks._locations(_bits(menu_ids), rows, None) == menu_ids


@pytest.mark.parametrize("target", tuple(LOCALE))
@pytest.mark.parametrize("stage", ("first_visible", "raw"))
def test_uniform_sparse_positions_across_sections(
    game: samples._Game, target: ReportLanguage, stage: Stage
) -> None:
    """An original support menu of 2 and 9 cannot be renumbered to 1 and 2."""
    packet = samples._packet(game, target, stage, 0, empty=False)
    raw = json.loads(packet.body)
    raw["rubric"] = raw["rubric"][:1]
    unit = raw["rubric"][0]
    for side in ("left", "right"):
        for version in raw[side]:
            rows = [p for s in version["sections"] for p in s["paragraphs"]]
            for i, row in enumerate(rows, 1):
                role = "supporting" if i in (2, 9) else "contrary"
                row["supporting"] = unit[role]
    packet = replace(packet, body=encoded(raw))
    value = blocks.payload(packet.body)
    doc = json.loads(value["input"])
    key = doc["rubric"][0]["id"]
    langs = [target, *(lang for lang in LOCALE if lang != target)]
    answer: Row = {"packet": doc["packet"]}
    for side in ("left", "right"):
        tags = {
            v["language"]: v["sections"][0]["paragraphs"][0]["id"][:8]
            for v in doc[side]
        }
        t, x, y = (tags[lang] for lang in langs)
        answer[side] = {
            key: {
                "uniform": f"{t}2;{t}9;",
                "siblings": f"{x}1:01000000,9:1/{y}1:01000000,9:1/stable",
                "assessment": "complete/kept/addressed_minor/2/true/",
                "reason": "Synthetic control.",
            }
        }
    answer.update(preference="tie", reason="Synthetic only.")
    assert _accept(value, answer)
    valid = blocks.decode(packet.body, answer)
    validate(packet, valid, linked=True, detailed=True)
    for side in ("left", "right"):
        row = answer[side][key]
        original = row["siblings"]
        for index in (0, 1):
            parts = original.split("/")
            tag = parts[index][:8]
            peer = parts[1 - index]
            other = ("R" if side == "left" else "L") + parts[index][1:]
            wrong = "0" if tag[-1] != "0" else "1"
            for substitute, rule in (
                (tag + "1:11", "panel_citation_sibling"),
                (tag + "1:1", "panel_citation_sibling"),
                (tag + "1:00000001", "panel_citation_sibling"),
                ("", "panel_alignment_stable_gap"),
                (peer, "panel_location_language"),
                (other, "panel_location_side"),
                (tag[:-1] + wrong + parts[index][8:], "panel_binding"),
                (tag + "1:01000000,9:10", "panel_location_format"),
                (tag + "1:01000000,9:2", "panel_location_format"),
                (tag + "1:01000000,1:1", "panel_location_order"),
                (tag + "1:01,9:1", "panel_location_format"),
                (tag + "1:01000000,17:1", "panel_location_order"),
                (tag + "1:01 private sentinel", "panel_location_format"),
            ):
                changed = parts.copy()
                changed[index] = substitute
                row["siblings"] = "/".join(changed)
                assert not _accept(value, answer)
                with pytest.raises(PanelRejection) as denied:
                    blocks.decode(packet.body, answer)
                assert denied.value.rule == rule
                assert "sentinel" not in str(denied.value)
            row["siblings"] = original.replace("stable", "shift")
            assert not _accept(value, answer)
            with pytest.raises(PanelRejection) as denied:
                blocks.decode(packet.body, answer)
            assert denied.value.rule == "panel_mode"
            # Omitting a still relevant but allowable ninth paragraph remains
            # representable. The decoder must never silently add it back.
            parts[index] = tag + "1:01"
            row["siblings"] = "/".join(parts)
            assert _accept(value, answer)
            omitted = blocks.decode(packet.body, answer)
            validate(packet, omitted, linked=True, detailed=True)
            assert omitted != valid
            row["siblings"] = original


def test_support_and_opposition_omissions_survive(game: samples._Game) -> None:
    packet = samples._packet(game, "zh-CN", "first_visible", 2, empty=False)
    original = samples._assessment(packet, 2)
    src = choices.from_citation(_answer(packet, original))
    body = blocks.payload(packet.body)
    old = r6.payload(packet.body, inline=True)
    for side in ("left", "right"):
        key = next(iter(src[side]))
        for keep in (0, 1):
            for field in ("some", "both_first", "second"):
                changed = deepcopy(src)
                entry = changed[side][key]
                group = entry if field == "some" else entry["siblings"]
                ids = group[field][:-1].split(";")
                assert len(ids) == 2
                group[field] = ids[keep] + ";"
                data = _adapt(changed)
                assert _accept(old, changed) and _accept(body, data)
                reply = blocks.decode(packet.body, data)
                validate(packet, reply, linked=True, detailed=True)
                assert reply == r6.decode(packet.body, changed) != original
    malformed = _adapt(src)
    malformed["left"][next(iter(src["left"]))]["extra"] = "private sentinel"
    with pytest.raises(PanelRejection) as denied:
        blocks.decode(packet.body, malformed)
    assert denied.value.rule == "panel_schema"
    malformed = _adapt(src)
    malformed["right"] = dict(reversed(malformed["right"].items()))
    with pytest.raises(PanelRejection) as denied:
        blocks.decode(packet.body, malformed)
    assert denied.value.rule == "panel_criterion_order"


def _capacity_schema(kind: str) -> Row:
    def obj(props: Row) -> Row:
        return {
            "type": "object",
            "properties": props,
            "required": list(props),
            "additionalProperties": False,
        }

    def fields(count: int) -> Row:
        return obj({str(i): {"type": "string"} for i in range(count)})

    if kind == "inline":
        # Only the root and its inline object consume this 5,001-field budget.
        return {**obj({"private-sentinel": fields(5000)}), "$defs": {}}
    if kind == "reused":
        # Stored root 2, definition 2,500. Only expansion reaches 5,002.
        refs = {key: {"$ref": "#/$defs/V1"} for key in ("private-sentinel", "b")}
        return {**obj(refs), "$defs": {"V1": fields(2500)}}
    assert kind == "enums"
    enums = {
        k: {"type": "string", "enum": [str(i) for i in range(n)]}
        for k, n in (("V1", 500), ("V2", 501))
    }
    return {
        **obj({k: {"$ref": f"#/$defs/{k}"} for k in enums}),
        "$defs": enums,
    }


def _capacity_record(error: Exception, expected: Row) -> None:
    from game_market_intel.api.bff_research_observation import (
        BffResearchObservation,
        _panel_failure,
    )
    from game_market_intel.services.experiment_panel_admission import PanelPreviewError

    assert _panel_failure(error) == expected
    records: list[str] = []
    try:
        raise PanelPreviewError("candidates") from error
    except PanelPreviewError as exc:
        BffResearchObservation(records.append).study_failure(exc)
    (line,) = records
    assert "private-sentinel" not in line
    assert {"phase": "candidates", **expected}.items() <= json.loads(line).items()


@pytest.mark.parametrize("game", [28], indirect=True)
def test_block_capacity_first_refusal(
    game: samples._Game, monkeypatch: pytest.MonkeyPatch
) -> None:
    from unittest.mock import Mock

    import httpx

    from game_market_intel.services import experiment_panel_preflight as preflight
    from game_market_intel.services.experiment_panel_comparison import Comparison

    send = Mock(side_effect=AssertionError("Unexpected dispatch"))
    monkeypatch.setattr(httpx.Client, "send", send)
    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    body = samples._packet(game, "zh-CN", "raw", 1, empty=False).body
    baseline = r6.payload(body, inline=True)
    candidate = wire._bind(blocks.payload(body))

    def check(value: Row, pair: Comparison) -> None:
        preflight._contract(
            body, value, choice=True, inline=False, blocks=True, comparison=pair
        )

    valid = Comparison()
    check(candidate, valid)
    assert len(valid.candidates) == 1
    for before, after in (
        ("reused", ""),
        ("inline", ""),
        ("", "enums"),
        ("", "reused"),
        ("reused", "enums"),
    ):
        original, current = deepcopy(baseline), deepcopy(candidate)
        if before:
            original["text"]["format"]["schema"] = _capacity_schema(before)
        if after:
            current["text"]["format"]["schema"] = _capacity_schema(after)
        blocked = Comparison()
        with monkeypatch.context() as patch:
            patch.setattr(r6, "payload", Mock(return_value=original))
            with pytest.raises(preflight.PanelSchemaError) as refusal:
                check(current, blocked)
        kind = before or after
        _capacity_record(
            refusal.value,
            {
                "reason": "structure",
                "comparison_side": "baseline" if before else "candidate",
                "other_side": "unchecked" if before else "passed",
                "schema_rule": "schema_enum_capacity"
                if kind == "enums"
                else "schema_field_limit",
                "capacity_basis": "internal_expanded"
                if kind == "reused"
                else "published_capacity",
            },
        )
        assert not blocked.candidates and not blocked.sizes

    # The two byte checks have the opposite order. Inject only after the
    # structural checks, leaving the SDK's serializer and size policy intact.
    doc = json.loads(candidate["input"])
    large = "private-sentinel" + "x" * blind_wire.POLICY.limit
    for large_prior, large_revised in ((True, False), (False, True), (True, True)):
        original, current = dict(baseline), dict(candidate)
        if large_prior:
            original["input"] = large
        if large_revised:
            current["input"] = large
        blocked = Comparison()
        with pytest.raises(blind_wire.BlindWireError) as denied:
            blocked.record(original, current, doc, valid.prior[0], valid.revised[0])
        size = denied.value.size
        assert size is not None and size > blind_wire.POLICY.limit
        _capacity_record(
            denied.value,
            {
                "reason": "request_size",
                "comparison_side": "candidate" if large_revised else "baseline",
                "other_side": "unchecked" if large_revised else "passed",
                "capacity_basis": "internal_wire",
                "limit": blind_wire.POLICY.limit,
                "request_bytes": size,
            },
        )
        assert not blocked.candidates and not blocked.sizes
    send.assert_not_called()


@pytest.mark.parametrize("game", [31], indirect=True)
def test_no_size_fallback_or_evidence_truncation(game: samples._Game) -> None:
    packet = samples._packet(game, "zh-CN", "raw", 1, empty=False)
    for n in (64, 128):
        body = encoded(_stress(packet.body, n, dense=True))
        value = blocks.payload(body)
        envelope = wire._bind(value)
        actual = wire._sdk_body(envelope)
        if n == 64:
            wire._compare(envelope, actual)
        else:
            assert len(actual) > 524_288
            with pytest.raises(blind_wire.BlindWireError) as denied:
                blind_wire.request_body(envelope)
            assert denied.value.code == "request_size"
