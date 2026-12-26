"""No-provider tests of semantic disputes that cannot be resolved by R1."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_scoring
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_blind import (
    Packet,
    Response,
    Sealed,
    first_packet,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import Freeze
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
    Counts,
    Link,
    LinkedResponse,
    _counts,
    conflict,
    measure,
    pending,
    validate,
)
from game_market_intel.research_reports.quality_pair.experiment_scoring import Pair
from game_market_intel.services.experiment_review import _payload, protocol

if TYPE_CHECKING:
    from test_experiment_assessment import freeze
    from test_experiment_blind import pins, visible
    from test_experiment_native import ballot
    from test_experiment_protocol import NOW
    from test_experiment_stream import independent, offers
else:
    from tests.unit.test_experiment_assessment import freeze
    from tests.unit.test_experiment_blind import pins, visible
    from tests.unit.test_experiment_native import ballot
    from tests.unit.test_experiment_protocol import NOW
    from tests.unit.test_experiment_stream import independent, offers


def linked_answer(body: str, disagree: bool = False) -> LinkedResponse:
    """Simulate anonymous citations in reading order. No production input."""
    data = json.loads(body)
    rating = ballot(body, disagree=False).model_dump(mode="json")

    def links(side: str) -> list[dict[str, object]]:
        if not data[side]:
            return []
        values = []
        for index, unit in enumerate(data["rubric"]):
            fields: dict[str, object] = {
                "code": unit["id"],
                "opposition": "addressed_minor" if unit["contrary"] else "none",
                "support": "partial",
                "limits": "kept",
                "alignment": "shift" if disagree else "stable",
            }
            for lang in data[side]:
                paragraphs = [p for s in lang["sections"] for p in s["paragraphs"]]
                matches = [
                    p["id"]
                    for p in paragraphs
                    if set(unit["supporting"]).intersection(p["supporting"])
                ]
                fields[LOCALE[lang["language"]]] = matches[:1]
            present = sum(bool(fields[key]) for key in LOCALE.values())
            if present < 3:
                fields["alignment"] = "gap"
            if fields[LOCALE[data["language"]]]:
                fields["support"] = "complete"
                if disagree and present < 3:
                    fields["limits"] = "uncertain"
            else:
                fields["support"] = "absent"
                fields["limits"] = "uncertain"
                if unit["contrary"]:
                    fields["opposition"] = "uncertain"
                rating[side][index].update(points=0, retained=False)
            values.append(fields)
        return values

    value = dict(
        **rating,
        left_links=links("left"),
        right_links=links("right"),
    )
    return LinkedResponse.model_validate_json(json.dumps(value))


def test_schema_and_instructions_are_frozen_together() -> None:
    assert protocol(linked=True) == PROTOCOL != protocol()
    payload = _payload("{}", linked=True)
    assert not payload["store"] and not payload["background"]
    assert payload["tools"] == []
    assert "missed_material" in payload["instructions"]
    schema = payload["text"]["format"]["schema"]
    assert set(schema["required"]) == set(LinkedResponse.model_fields)
    assert set(schema["$defs"]["Link"]["required"]) == set(Link.model_fields)


@pytest.mark.parametrize("offer", [False, True])
def test_semantic_conflict_with_agreeing_grades(
    monkeypatch: pytest.MonkeyPatch, offer: bool
) -> None:
    inputs = offers() if offer else independent()
    plan, receipt = freeze(inputs, uuid4(), NOW)
    readings = visible(inputs)

    for language in LOCALE:
        votes: list[Sealed] = []
        packets: list[Packet] = []
        for i in range(3):
            monkeypatch.setattr(experiment_scoring, "randbits", lambda n, x=i: x % 2)
            packet = first_packet(
                plan,
                inputs,
                receipt,
                frozen=plan.key,
                at=NOW,
                candidate=readings,
                pins=pins(readings),
                criteria=("qualifications", "uncertainty"),
                language=language,
                reviewer=digest(["voter", i]),
            )
            packets.append(packet)
            answer = linked_answer(packet.body, disagree=i == 1)
            validate(packet, answer, linked=True)
            votes.append(
                packet.seal(
                    plan, answer, expected=packet.key, context=digest(["context", i])
                )
            )
        a, b, judge = votes
        assert a.audit.assignment.candidate != b.audit.assignment.candidate
        assert not Pair(a.audit, b.audit).needs_ruling(plan)
        assert conflict(a, b) and not conflict(a, judge)
        with pytest.raises(ValueError):
            measure(plan, [a, b])
        with pytest.raises(ValueError):
            measure(plan, [a, b, a])
        with pytest.raises(ValueError):
            measure(plan, [a, judge, b])
        counts = measure(plan, votes)
        assert counts is not None
        for side in counts:
            assert side.applicable == len(plan.inventory)
            assert side.opposed == sum(bool(u.contrary) for u in plan.inventory)
            assert side.unresolved == side.initial_agreement == 0
        one = a.response
        assert isinstance(one, LinkedResponse)
        with pytest.raises(ValueError):
            validate(packets[0], one, linked=False)
        old = ballot(packets[0].body, disagree=False)
        with pytest.raises(ValueError):
            validate(packets[0], old, linked=True)
        with pytest.raises(ValueError):
            Response.model_validate_json(one.model_dump_json())
        first, *rest = one.left_links
        for changes in (
            {"code": rest[0].code},
            {"en": one.right_links[0].en},
            {"zh_tw": first.en},
            {"zh_cn": first.zh_cn * 2},
            {"zh_cn": ()},
            {"support": "unsupported"},
            {"limits": "lost"},
            {"opposition": "missed_material"},
        ):
            item = first.model_copy(update=changes)
            bad = one.model_copy(update={"left_links": (item, *rest)})
            with pytest.raises(ValueError):
                validate(packets[0], bad, linked=True)
        with pytest.raises(ValueError):
            validate(packets[0], one.model_copy(update={"left_links": ()}), linked=True)
        assert isinstance(judge.response, LinkedResponse)
        one = judge.response
        first, *rest = one.left_links
        uncertain = first.model_copy(update={"alignment": "uncertain"})
        altered = one.model_copy(update={"left_links": (uncertain, *rest)})
        validate(packets[2], altered, linked=True)
        other = packets[2].seal(
            plan, altered, expected=packets[2].key, context=digest(["context", 2])
        )
        unresolved = measure(plan, [a, b, other])
        assert unresolved and sum(row.unresolved for row in unresolved) == 1


type Panel = tuple[Freeze, Packet, Packet, Packet]


@pytest.fixture(scope="module", params=tuple(LOCALE))
def panel(request: pytest.FixtureRequest) -> Panel:
    inputs = independent()
    plan, receipt = freeze(inputs, uuid4(), NOW)
    readings = visible(inputs)

    def packet(index: int) -> Packet:
        return first_packet(
            plan,
            inputs,
            receipt,
            frozen=plan.key,
            at=NOW,
            candidate=readings,
            pins=pins(readings),
            criteria=("qualifications", "uncertainty"),
            language=request.param,
            reviewer=digest(["independent", index]),
        )

    return plan, packet(0), packet(1), packet(2)


def _vote(
    plan: Freeze,
    packet: Packet,
    *,
    shift: int | None = None,
    omit: tuple[str, ...] = (),
    uncertain: bool = False,
) -> Sealed:
    """Both arms have a complete first unit and an opposed second unit."""
    data = linked_answer(packet.body).model_dump(mode="json")
    for side in ("left", "right"):
        links = data[f"{side}_links"]
        if shift is not None:
            links[shift]["alignment"] = "shift"
        opposed = links[1]
        for field in omit:
            opposed[field] = []
            opposed["alignment"] = "gap"
        if uncertain:
            opposed["alignment"] = "uncertain"
        grade = data[side][1]
        grade.update(points=0, retained=False)
        if LOCALE[packet.assignment.display.language] in omit:
            opposed.update(support="absent", limits="uncertain", opposition="uncertain")
        else:
            opposed["opposition"] = "missed_material"
            grade["errors"] = ["missed_counterevidence"]
    reply = LinkedResponse.model_validate_json(json.dumps(data))
    validate(packet, reply, linked=True)
    return packet.seal(plan, reply, expected=packet.key, context=digest(packet.key))


@pytest.mark.parametrize("disputed", [0, 1])
def test_third_conflict_preserves_agreed_result(panel: Panel, disputed: int) -> None:
    plan, one, two, third = panel
    votes = [
        _vote(plan, one),
        _vote(plan, two, shift=disputed),
        _vote(plan, third, shift=1 - disputed),
    ]
    counts = measure(plan, votes)
    assert counts == (Counts(2, 1, 1, 1, 1, 1, 0),) * 2
    assert pending(votes, counts)


def test_unresolved_alignment_retains_shared_material_miss(panel: Panel) -> None:
    plan, one, two, third = panel
    votes = [
        _vote(plan, one),
        _vote(plan, two, shift=1),
        _vote(plan, third, uncertain=True),
    ]
    counts = measure(plan, votes)
    assert counts == (Counts(2, 1, 1, 1, 1, 1, 0),) * 2
    assert pending(votes, counts)


def test_absent_target_still_requires_a_sibling_judgment(panel: Panel) -> None:
    plan, one, two, third = panel
    missing = (LOCALE[one.assignment.display.language],)
    absent = [_vote(plan, p, omit=missing) for p in (one, two)]
    assert measure(plan, absent) == (Counts(2, 1, 1, 0, 2, 0, 0),) * 2
    uncertain = [_vote(plan, p, omit=missing, uncertain=True) for p in (one, two)]
    expected = (Counts(2, 1, 1, 0, 1, 1, 0),) * 2
    assert measure(plan, uncertain) == expected
    # A second reason to flag this unit must not count it twice.
    votes = [
        uncertain[0],
        _vote(plan, two, shift=0, omit=missing, uncertain=True),
        _vote(plan, third, omit=missing),
    ]
    assert measure(plan, votes) == (Counts(2, 1, 1, 0, 0, 1, 0),) * 2


def test_arbitrate_different_language_coverage_not_private_ids(panel: Panel) -> None:
    plan, one, two, third = panel
    target = LOCALE[one.assignment.display.language]
    a, b = (key for key in LOCALE.values() if key != target)
    first = _vote(plan, one, omit=(a,))
    same = _vote(plan, two, omit=(a,))
    other = _vote(plan, two, omit=(b,))
    assert not conflict(first, same)
    assert not Pair(first.audit, other.audit).needs_ruling(plan)
    assert conflict(first, other)
    with pytest.raises(ValueError):
        measure(plan, [first, other])
    counts = measure(plan, [first, other, _vote(plan, third, omit=(b,))])
    assert counts == (Counts(2, 1, 1, 1, 1, 0, 0),) * 2
    unresolved = measure(plan, [first, other, _vote(plan, third, omit=(a, b))])
    assert unresolved == (Counts(2, 1, 1, 1, 1, 1, 0),) * 2


def test_partial_missing_and_no_repair_denominators(panel: Panel) -> None:
    plan, one, _, _ = panel
    reply = _vote(plan, one).response
    assert isinstance(reply, LinkedResponse)
    links = reply.left_links
    assert _counts(plan, "partial", links, links, None) == Counts(2, 1, 1, 1, 2, 0, 0)
    for outcome in ("missing", "failed"):
        assert _counts(plan, outcome, (), (), None) == Counts(2, 0, 1, 0, 0, 0, 2)
    assert _counts(plan, "not_applicable", (), (), None) == Counts(0, 0, 0, 0, 0, 0, 0)
