"""Synthetic checks against the original grade, evidence and arbitration rules."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_blind import (
    Packet,
    Sealed,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import Freeze
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    expand,
    project,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    Counts,
    LinkedResponse,
    conflict,
    measure,
    pending,
    validate,
)
from game_market_intel.research_reports.quality_pair.experiment_scoring import (
    Pair,
    Ruling,
)

if TYPE_CHECKING:
    import test_experiment_panel_relations as related
else:
    from tests.unit import test_experiment_panel_relations as related

panel = related.panel  # Reuse the three independent, language-parametrized packets.
SIDES = ("left", "right")


def _locations(data: Row) -> list[Row]:
    return [
        paragraph
        for side in SIDES
        for version in data[side]
        for section in version["sections"]
        for paragraph in section["paragraphs"]
    ]


def _short(packet: Packet, original: LinkedResponse) -> Row:
    """Independent encoder by position. No production conversion helpers."""
    full = json.loads(packet.body)
    projected = project(packet.body)
    assert project(packet.body) == projected
    view = json.loads(projected)

    def bind(before: list[Row], after: list[Row]) -> dict[str, str]:
        codes: dict[str, str] = {}
        for source, target in zip(before, after, strict=True):
            long, short = source["id"], target["id"]
            assert isinstance(short, str) and 0 < len(short) < len(long)
            assert long not in codes and short not in codes.values()
            codes[long] = short
            target["id"] = long
        return codes

    units = bind(full["rubric"], view["rubric"])
    ids = bind(_locations(full), _locations(view))
    assert view == full  # Includes every evidence role, language, order and text.
    data = original.model_dump(mode="json")
    for side in SIDES:
        links = data.pop(f"{side}_links")
        for rating, link in zip(data[side], links, strict=True):
            assert rating.keys() & link.keys() == {"code"}
            assert rating["code"] == link["code"]
            rating.update(link)
            rating["code"] = units[link["code"]]
            for field in LOCALE.values():
                rating[field] = [ids[k] for k in link[field]]
    return data


def _seal(plan: Freeze, packet: Packet, reply: LinkedResponse) -> Sealed:
    validate(packet, reply, linked=True)
    return packet.seal(plan, reply, expected=packet.key, context=digest(packet.key))


def _replay(plan: Freeze, packet: Packet, original: Sealed) -> Sealed:
    assert isinstance(original.response, LinkedResponse)
    answer = _short(packet, original.response)
    snapshot = deepcopy(answer)
    decoded = expand(packet.body, answer)
    assert answer == snapshot
    assert isinstance(decoded, LinkedResponse)
    assert decoded.model_dump(mode="json") == original.response.model_dump(mode="json")
    # Check replay of the canonical answer under the SAME synthetic assignment.
    # Distinct generation protocols must keep separate wire and operation pins.
    restored = LinkedResponse.model_validate_json(decoded.model_dump_json())
    vote = _seal(plan, packet, restored)
    assert vote.audit.ballot.key == original.audit.ballot.key
    assert vote.audit.read(plan) == original.audit.read(plan)
    assert vote.key == original.key
    return vote


def test_target_and_sibling_coverage(panel: related.Panel) -> None:
    plan, packet, _, _ = panel
    target = LOCALE[packet.assignment.display.language]
    a, b = (key for key in LOCALE.values() if key != target)
    for absent in ((), (a,), (b,), (a, b), (target,), (target, a), (target, a, b)):
        original = related._vote(plan, packet, omit=absent)
        _replay(plan, packet, original)
    # Vary only one side. Missing target does not erase sibling judgments.
    d = related.linked_answer(packet.body).model_dump(mode="json")
    # First unit has no contrary source. An entirely unlocated unit remains
    # in the denominator and must not be treated as an absent side.
    d["left_links"][0].update(
        {field: [] for field in LOCALE.values()},
        support="absent",
        limits="uncertain",
        opposition="none",
        alignment="gap",
    )
    d["left"][0].update(points=0, retained=False, errors=[])
    d["left_links"][1][target] = []
    d["left_links"][1].update(
        support="absent", limits="uncertain", opposition="uncertain", alignment="shift"
    )
    d["left"][1].update(points=0, retained=False, errors=[])
    d["right_links"][1].update({a: [], b: [], "alignment": "gap"})
    d["preference"] = "right"
    d["reason"] = "Synthetic asymmetric assessment."
    original = _seal(plan, packet, LinkedResponse.model_validate_json(json.dumps(d)))
    vote = _replay(plan, packet, original)
    assert vote.audit.ballot.left.items[1].points == 0
    assert vote.audit.ballot.right.items[1].points == 2


def test_failed_side_remains_in_denominator(panel: related.Panel) -> None:
    plan, packet, _, _ = panel
    missing = packet.assignment.candidate
    d = json.loads(packet.body)
    d[missing] = []
    p = replace(
        packet,
        body=json.dumps(d),
        outcomes=(
            ("failed", "delivered") if missing == "left" else ("delivered", "failed")
        ),
    )
    original = _seal(plan, p, related.linked_answer(p.body))
    vote = _replay(plan, p, original)
    baseline, candidate, _ = vote.audit.read(plan)
    assert (baseline.denominator, candidate.denominator, candidate.points) == (4, 4, 0)
    bad = _short(p, related.linked_answer(p.body))
    bad["preference"] = "left"
    with pytest.raises(ValueError):
        _seal(plan, p, expand(p.body, bad))


def test_distinct_meanings_of_zero(panel: related.Panel) -> None:
    plan, packet, _, _ = panel
    d = related.linked_answer(packet.body).model_dump(mode="json")
    # Same score, but one side has a located claim without adequate support,
    # and the other has a material omission AND an independent critical finding.
    d["left_links"][1]["support"] = "unsupported"
    d["left"][1].update(points=0, retained=False, errors=[])
    d["right_links"][1]["opposition"] = "missed_material"
    d["right"][1].update(
        points=0, retained=False, errors=["reversal", "missed_counterevidence"]
    )
    original = _seal(plan, packet, LinkedResponse.model_validate_json(json.dumps(d)))
    _replay(plan, packet, original)
    d["left_links"][1].update(support="partial", opposition="missed_minor")
    d["left"][1].update(points=1, retained=True)
    original = _seal(plan, packet, LinkedResponse.model_validate_json(json.dumps(d)))
    _replay(plan, packet, original)


def test_reject_invalid_single_items(panel: related.Panel) -> None:
    plan, packet, foreign, _ = panel
    base = _short(packet, related.linked_answer(packet.body))
    target = LOCALE[packet.assignment.display.language]
    other = next(lang for lang in LOCALE.values() if lang != target)
    left, right = base["left"][1], base["right"][1]
    assert left[target] and right[target] and left[other]

    def reject(answer: Row) -> None:
        with pytest.raises(ValueError):
            _seal(plan, packet, expand(packet.body, answer))

    # A wrong packet cannot be repaired by positional short codes.
    reject({**base, "packet": foreign.code})
    reject({**base, "left_links": []})
    reject({**base, "left": base["left"][:-1]})
    reject({**base, "left": base["left"][::-1]})
    reject({**base, "left": [*base["left"], left]})
    patch: Row
    for patch in (  # Single-field corruptions of the same bound answer.
        {"code": base["left"][0]["code"]},
        {target: right[target]},
        {target: ["invalid-unknown-id"]},
        {"unexpected": True},
        {target: left[other]},
        {target: left[target] * 2},
        {target: []},
        {other: []},  # stable requires three located versions
        {"alignment": "gap"},
        {"opposition": "none"},
        {"opposition": "missed_minor"},  # two points cannot stand
        {"support": "partial"},
        {"limits": "lost"},
        {"support": "unsupported"},
        {"points": True},
        {"points": 0},  # still retained
        {"points": 1, "errors": ["reversal"]},
        {"reason": "  "},
        {"points": 0, "retained": False, "opposition": "missed_material"},
        {"points": 0, "retained": False, "errors": ["missed_counterevidence"]},
    ):
        bad = deepcopy(base)
        bad["left"][1].update(patch)
        reject(bad)
    # Isolate the missing-target counterevidence rule from the alignment rule.
    bad = deepcopy(base)
    bad["left"][1].update(
        {target: []},
        support="absent",
        limits="uncertain",
        alignment="gap",
        points=0,
        retained=False,
        opposition="addressed_minor",
    )
    reject(bad)


def test_coverage_arbitration(panel: related.Panel) -> None:
    plan, one, two, third = panel
    target = LOCALE[one.assignment.display.language]
    a, b = (key for key in LOCALE.values() if key != target)

    def run(packet: Packet, omitted: tuple[str, ...]) -> Sealed:
        return _replay(plan, packet, related._vote(plan, packet, omit=omitted))

    first, second = run(one, (a,)), run(two, (b,))
    assert not conflict(first, run(two, (a,)))
    assert conflict(first, second)
    assert not Pair(first.audit, second.audit).needs_ruling(plan)
    with pytest.raises(ValueError):
        measure(plan, [first, second])
    with pytest.raises(ValueError):
        measure(plan, [first, second, first])
    votes = [first, second, run(third, (b,))]
    counts = measure(plan, votes)
    assert counts == (Counts(2, 1, 1, 1, 1, 0, 0),) * 2
    assert not pending(votes, counts)
    votes = [first, second, run(third, (a, b))]
    counts = measure(plan, votes)
    assert counts == (Counts(2, 1, 1, 1, 1, 1, 0),) * 2
    assert pending(votes, counts)
    votes = [
        _replay(plan, p, related._vote(plan, p, omit=(target,), uncertain=True))
        for p in (one, two)
    ]
    assert not conflict(votes[0], votes[1])
    assert pending(votes, measure(plan, votes))


def test_grade_arbitration(panel: related.Panel) -> None:
    plan, one, two, third = panel

    def run(packet: Packet, points: int) -> Sealed:
        data = related.linked_answer(packet.body).model_dump(mode="json")
        for side in SIDES:
            data[side][0].update(points=points, retained=points > 0)
        reply = LinkedResponse.model_validate_json(json.dumps(data))
        original = _seal(plan, packet, reply)
        return _replay(plan, packet, original)

    first, second = run(one, 2), run(two, 1)
    x, y = first.audit, second.audit
    assert Pair(x, y).needs_ruling(plan) and not conflict(first, second)
    for points in (1, 0):
        judge = run(third, points)
        votes = [first, second, judge]
        waiting = pending(votes, measure(plan, votes))
        assert waiting == (points == 0)
        ruling = Ruling(
            (x.ballot.key, y.ballot.key), judge.audit, digest(judge.response.reason)
        )
        result = Pair(x, y, ruling, waiting).scores_if_resolved(plan)
        if waiting:
            assert result is None
        else:
            assert result is not None
            assert (result[0].points, result[1].points) == (3, 3)
