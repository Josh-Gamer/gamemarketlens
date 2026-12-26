"""R4/R5 paired codec and scoring controls. No provider or model behavior test."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.publication.study_reading import Paragraph, Section, _evidence
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_citation as r5,
)
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_ordered as r4,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_blind import (
    Packet,
    Sealed,
    _Draft,
    _mask,
)
from game_market_intel.research_reports.quality_pair.experiment_diagnostic import (
    PanelRejection,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    Custody,
    Freeze,
    Unit,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    LinkedResponse,
    measure,
    pending,
    validate,
)
from game_market_intel.research_reports.quality_pair.experiment_scoring import (
    Assignment,
    Pair,
    Presentation,
    Ruling,
    Stage,
)
from game_market_intel.research_reports.quality_pair.experiment_stream import Inputs
from game_market_intel.research_reports.report_language import ReportLanguage

if TYPE_CHECKING:
    from test_experiment_assessment import freeze
    from test_experiment_panel_citation import _answer
    from test_experiment_panel_compact import _seal, _short
    from test_experiment_protocol import NOW
    from test_experiment_stream import independent, offers
else:
    from tests.unit.test_experiment_assessment import freeze
    from tests.unit.test_experiment_panel_citation import _answer
    from tests.unit.test_experiment_panel_compact import _seal, _short
    from tests.unit.test_experiment_protocol import NOW
    from tests.unit.test_experiment_stream import independent, offers


@dataclass(frozen=True)
class _Game:
    inputs: Inputs
    plan: Freeze
    custody: Custody
    criteria: tuple[str, ...]


@pytest.fixture(scope="module", params=[28, 31])
def game(request: pytest.FixtureRequest) -> _Game:
    n = request.param
    inputs = independent() if n == 28 else offers()
    plan, custody = freeze(inputs, uuid4(), NOW)
    criteria = tuple(f"Fixture {n}, finding {i}, qualify its scope." for i in range(n))
    keys = [e.key for e in custody.evidence]
    units = tuple(
        Unit(
            key=f"finding-{i}",
            criterion=digest(text),
            dimension="judgment" if i % 2 else "fact",
            supporting=(keys[i % len(keys)],),
            contrary=(keys[(i + 1) % len(keys)],),
            important=i % 3 == 0,
        )
        for i, text in enumerate(criteria)
    )
    plan = plan.model_copy(update={"inventory": units})
    plan.verify(inputs, custody, expected=plan.key, at=NOW)
    return _Game(inputs, plan, custody, criteria)


_WORDS = {
    "en": ("Only in the first week.", "Every week."),
    "zh-CN": ("仅限第一周。", "每周均适用。"),
    "zh-TW": ("僅限第一週。", "每週均適用。"),
}


def _draft(
    game: _Game, target: ReportLanguage, lang: ReportLanguage, arm: int
) -> _Draft:
    sections = []
    refs: set[str] = set()
    for i, unit in enumerate(game.plan.inventory):
        kind = i % 7
        # The first item has two relevant paragraphs. Only one supports it.
        parts = []
        for j in range(2 if kind == 0 else 1):
            if kind == 5 and lang == target:
                continue
            contrary = bool(j) or kind in (1, 4) or (kind == 3 and lang != target)
            parts.append(
                Paragraph(
                    unit_id=f"statement-{i}-{j}",
                    text=f"{arm + 1}.{i} " + _WORDS[lang][int(contrary or kind == 2)],
                    credit="",
                    details=(),
                    supporting=unit.contrary if contrary else unit.supporting,
                    opposing=unit.supporting if contrary else unit.contrary,
                )
            )
            refs.update((*unit.supporting, *unit.contrary))
        entry = Section(key=unit.key, title=f"Item {i}", paragraphs=tuple(parts))
        sections.append(entry)
    evidence = _evidence(
        JointReportExport.model_validate_json(game.inputs.canonical),
        sorted(refs),
        game.inputs.packet["evidence"],
        lang,
    )
    return _Draft(lang, tuple(sections), evidence)


def _packet(
    game: _Game, target: ReportLanguage, stage: Stage, reader: int, *, empty: bool
) -> Packet:
    key = [game.plan.key, target, stage, empty]
    pins = [digest([key, arm]) for arm in (0, 1)]
    display = Presentation(
        freeze=game.plan.key,
        language=target,
        stage=stage,
        reviewer=digest(["reviewer", reader]),
        left=pins[reader % 2],
        right=pins[1 - reader % 2],
    )
    return _mask(
        game.plan,
        game.inputs,
        game.custody,
        Assignment(display, "left" if reader % 2 else "right"),
        game.criteria,
        tuple(_draft(game, target, lang, 0) for lang in LOCALE),
        () if empty else tuple(_draft(game, target, lang, 1) for lang in LOCALE),
        ("delivered", "not_applicable" if empty else "delivered"),
        digest([key, reader]),
    )


def _assessment(packet: Packet, reader: int) -> LinkedResponse:
    doc = json.loads(packet.body)
    vote: Row = dict(packet=doc["packet"], preference="tie", reason="Paired fixture.")
    for side in ("left", "right"):
        rows: list[Row] = []
        links: list[Row] = []
        vote[side] = rows
        vote[side + "_links"] = links
        if not doc[side]:
            continue
        # Two readers disagree about a limitation. The arbiter concurs with
        # the first. The arms differ so a left/right swap changes the score.
        reduced = reader == 1 or side != packet.assignment.candidate
        choices = (
            ("partial", "stable", "kept", 1),
            ("unsupported", "stable", "kept", 0),
            ("partial", "stable", "lost", 1),
            ("complete", "shift", "kept", 2),
            ("uncertain", "uncertain", "uncertain", 0),
            ("absent", "gap", "uncertain", 0),
            ("complete", "stable", "lost" if reduced else "kept", 1 if reduced else 2),
        )
        for i, unit in enumerate(doc["rubric"]):
            support, alignment, limits, points = choices[i % len(choices)]
            opposition = "missed_material" if i % 7 == 1 else "addressed_material"
            locations = {
                LOCALE[v["language"]]: [p["id"] for p in v["sections"][i]["paragraphs"]]
                for v in doc[side]
            }
            links.append(
                dict(
                    code=unit["id"],
                    **locations,
                    support=support,
                    alignment=alignment,
                    limits=limits,
                    opposition="uncertain" if support == "absent" else opposition,
                )
            )
            rows.append(
                dict(
                    code=unit["id"],
                    points=points,
                    retained=points > 0,
                    errors=["missed_counterevidence"] if i % 7 == 1 else [],
                    reason=f"Scope check {i}, {support}, {limits}.",
                )
            )
    return LinkedResponse.model_validate_json(json.dumps(vote))


def _ordered(packet: Packet, answer: LinkedResponse) -> Row:
    data = _short(packet, answer)
    for side in ("left", "right"):
        for row in data[side]:
            for field in LOCALE.values():
                row[field] = "".join(code + ";" for code in row[field])
    return data


def _compare(game: _Game, packet: Packet, reader: int) -> tuple[Sealed, Sealed]:
    original = _assessment(packet, reader)
    old, new = r4.payload(packet.body), r5.payload(packet.body)
    assert old["input"] == new["input"]
    before = _ordered(packet, original)
    after = _answer(packet, original)
    for side in ("left", "right"):
        size = len(getattr(original, side))
        patterns = []
        for request, reply in ((old, before), (new, after)):
            schema = request["text"]["format"]["schema"]
            rule = schema["properties"][side]
            assert rule["minItems"] == rule["maxItems"] == size
            props = schema["$defs"][side + "Entry"]["properties"]
            patterns.append(props)
            for field, spec in props.items():
                if "pattern" in spec:
                    rx = re.compile(spec["pattern"])
                    assert all(rx.fullmatch(item[field]) for item in reply[side])
        for name, spec in patterns[1].items():
            if name != "relation":
                assert spec == patterns[0][name]
    a = r4.decode(packet.body, before)
    b = r5.decode(packet.body, after)
    assert original == a == b
    # Compare canonical decisions on a single synthetic assignment only.
    # The real protocol pins, requests and receipts remain non-interchangeable.
    x, y = _seal(game.plan, packet, a), _seal(game.plan, packet, b)
    assert x == y == _seal(game.plan, packet, original)
    return x, y


@pytest.mark.parametrize("language", tuple(LOCALE))
@pytest.mark.parametrize("stage", ("first_visible", "raw"))
def test_paired_decisions_and_adjudication(
    game: _Game, language: ReportLanguage, stage: Stage
) -> None:
    old: list[Sealed] = []
    new: list[Sealed] = []
    for i in range(3):
        a, b = _compare(game, _packet(game, language, stage, i, empty=False), i)
        old.append(a)
        new.append(b)
    scores = []
    for votes in (old, new):
        one, two, third = (v.audit for v in votes)
        assert Pair(one, two).needs_ruling(game.plan)
        ruling = Ruling((one.ballot.key, two.ballot.key), third, digest("limitation"))
        counts = measure(game.plan, votes)
        assert counts and pending(votes, counts)  # Keep uncertain findings.
        pair = Pair(one, two, ruling, review_pending=True)
        result = pair.scores_if_resolved(game.plan)
        assert result
        base, candidate, _ = result
        n = len(game.plan.inventory)
        assert base.denominator == candidate.denominator == 2 * n
        assert candidate.points - base.points == n // 7
        assert base.errors == candidate.errors
        assert "missed_counterevidence" in base.errors
        scores.append((counts, result))
    assert scores[0] == scores[1]


@pytest.mark.parametrize("reader", (0, 1))
def test_empty_arm_and_no_silent_repair(game: _Game, reader: int) -> None:
    packet = _packet(game, "zh-TW", "raw", reader, empty=True)
    side = packet.assignment.candidate
    present = "right" if side == "left" else "left"
    a, b = _compare(game, packet, reader)
    for vote in (a, b):
        assert not getattr(vote.response, side)
        assert vote.audit.read(game.plan)[1].denominator == 0
    original = _assessment(packet, reader)
    for index in (0, 1, 3):
        links = list(getattr(original, present + "_links"))
        links[index] = links[index].model_copy(
            update={"support": "complete", "alignment": "stable"}
        )
        bad = original.model_copy(update={present + "_links": tuple(links)})
        before = _ordered(packet, bad)
        after = _answer(packet, bad)
        # R4 allows the selection on the wire. R5 rejects only the invalid
        # combination. Neither independent decoder can rescue it by dropping ids.
        schema = r4.payload(packet.body)["text"]["format"]["schema"]
        props = schema["$defs"][present + "Entry"]["properties"]
        for field in LOCALE.values():
            assert re.fullmatch(props[field]["pattern"], before[present][index][field])
        schema = r5.payload(packet.body)["text"]["format"]["schema"]
        props = schema["$defs"][present + "Entry"]["properties"]
        pattern = props["relation"]["pattern"]
        assert not re.fullmatch(pattern, after[present][index]["relation"])
        for codec, answer in ((r4, before), (r5, after)):
            snapshot = deepcopy(answer)
            decoded = codec.decode(packet.body, answer)
            assert decoded == bad and answer == snapshot
            with pytest.raises(PanelRejection) as refused:
                validate(packet, decoded, linked=True)
            assert refused.value.rule == "panel_citation"
