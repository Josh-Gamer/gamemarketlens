"""Synthetic R6 judgments. Exercise the independent reader even for impossible wires."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_choice as r6,
)
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_citation as r5,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_diagnostic import (
    Failure,
    PanelRejection,
    public_rule,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    measure,
    pending,
    validate,
)
from game_market_intel.research_reports.quality_pair.experiment_scoring import (
    Pair,
    Ruling,
    Stage,
)
from game_market_intel.research_reports.report_language import ReportLanguage

if TYPE_CHECKING:
    import test_experiment_panel_citation_equivalence as paired
    from test_experiment_panel_citation import _answer
    from test_experiment_panel_compact import _seal
else:
    from tests.unit import test_experiment_panel_citation_equivalence as paired
    from tests.unit.test_experiment_panel_citation import _answer
    from tests.unit.test_experiment_panel_compact import _seal

game = paired.game


def from_citation(answer: Row) -> Row:
    """Only for fixtures. Never convert a prior ballot in the application."""
    result: Row = {"packet": answer["packet"]}
    for arm in ("left", "right"):
        items: Row = {}
        for row in answer[arm]:
            code, body = row["relation"].split(":")
            target, first, second, support, alignment = body.split("/")
            mode = "empty" if support == "absent" else "some"
            if support == "complete":
                mode = "uniform" if alignment == "stable" else "full"
            siblings = {}
            if first:
                siblings["both_first" if second else "first"] = first
            if second:
                siblings["second"] = second
            siblings["alignment"] = alignment
            rating = "/".join(
                (
                    support,
                    row["limits"],
                    row["opposition"],
                    str(row["points"]),
                    str(row["retained"]).lower(),
                    "".join(key + ";" for key in row["errors"]),
                )
            )
            assert code not in items
            items[code] = {
                mode: target,
                "siblings": siblings,
                "assessment": rating,
                "reason": row["reason"],
            }
        result[arm] = items or []
    result.update(preference=answer["preference"], reason=answer["reason"])
    return result


def _allowed(schema: Row, value: object, defs: Row) -> bool:
    if "$ref" in schema:
        return _allowed(defs[schema["$ref"][8:]], value, defs)
    if "anyOf" in schema:
        return sum(_allowed(x, value, defs) for x in schema["anyOf"]) == 1
    if schema["type"] == "object":
        return (
            isinstance(value, dict)
            and list(value) == schema["required"]
            and all(
                _allowed(schema["properties"][k], v, defs) for k, v in value.items()
            )
        )
    if schema["type"] == "array":
        return value == []
    return (
        isinstance(value, str)
        and schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", 2000)
        and ("enum" not in schema or value in schema["enum"])
        and ("pattern" not in schema or re.search(schema["pattern"], value) is not None)
    )


@pytest.mark.parametrize("language", tuple(LOCALE))
@pytest.mark.parametrize("stage", ("first_visible", "raw"))
def test_independent_choices_and_ruling(
    game: paired._Game, language: ReportLanguage, stage: Stage
) -> None:
    before = []
    after = []
    for reader in range(3):
        packet = paired._packet(game, language, stage, reader, empty=False)
        original = paired._assessment(packet, reader)
        answer = from_citation(_answer(packet, original))
        wire = r6.payload(packet.body)
        assert wire["input"] == r5.payload(packet.body)["input"]
        schema = wire["text"]["format"]["schema"]
        assert _allowed(schema, answer, schema["$defs"])
        received = r6.decode(packet.body, answer)
        validate(packet, received, linked=True, detailed=True)
        assert original == received
        before.append(_seal(game.plan, packet, original))
        after.append(_seal(game.plan, packet, received))
    assert before == after
    scores = []
    for votes in (before, after):
        a, b, c = (vote.audit for vote in votes)
        assert Pair(a, b).needs_ruling(game.plan)
        decision = Ruling((a.ballot.key, b.ballot.key), c, digest("scope"))
        counts = measure(game.plan, votes)
        assert counts and pending(votes, counts)
        pair = Pair(a, b, decision, review_pending=True)
        result = pair.scores_if_resolved(game.plan)
        assert result and result[0].denominator == len(game.plan.inventory) * 2
        scores.append((counts, result))
    assert scores[0] == scores[1]


@pytest.mark.parametrize("reader", (0, 1, 2))
def test_first_independent_rejection(game: paired._Game, reader: int) -> None:
    p = paired._packet(game, "en", "raw", reader, empty=False)
    original = paired._assessment(p, reader)
    source = _answer(p, original)
    schema = r6.payload(p.body)["text"]["format"]["schema"]
    doc = json.loads(r6.payload(p.body)["input"])
    labels = [
        [x["id"] + ";" for s in v["sections"] for x in s["paragraphs"]]
        for v in doc["left"]
    ]
    t = labels[0][0]
    wrong = labels[0][1]
    b = labels[1][0]
    c = labels[2][0]

    def refuse(
        rule: str,
        rating: str,
        locations: tuple[str, str, str] = (t, b, c),
        align: str = "stable",
    ) -> None:
        changed = deepcopy(source)
        row = changed["left"][0]
        code = row["relation"].split(":")[0]
        support, limits, opposition, points, retained, errors = rating.split("/")
        row.update(
            relation=code + ":" + "/".join((*locations, support, align)),
            limits=limits,
            opposition=opposition,
            points=int(points),
            retained=retained == "true",
            errors=errors.split(",") if errors else [],
        )
        answer = from_citation(changed)
        assert not _allowed(schema, answer, schema["$defs"]), rule
        with pytest.raises(PanelRejection) as refused:
            decoded = r6.decode(p.body, answer)
            validate(p, decoded, linked=True, detailed=True)
        code = refused.value.rule
        assert code == "panel_" + rule
        assert Failure(code=code).category == "content"
        assert public_rule(code) == "panel_" + rule.split("_")[0]

    empty = ("", b, c)
    absent = "absent/uncertain/uncertain/0/false/"
    low = "partial/kept/uncertain/1/true/"
    high = "complete/kept/uncertain/2/true/"
    refuse("presence_selected_absent", absent)
    refuse("presence_missing_present", low, empty, "gap")
    refuse(
        "presence_absent_points", "absent/uncertain/uncertain/1/false/", empty, "gap"
    )
    refuse("presence_absent_limits", "absent/lost/uncertain/0/false/", empty, "gap")
    refuse("presence_absent_points", "absent/kept/none/2/true/reversal", empty)
    refuse(
        "opposition_absent_treatment",
        "absent/uncertain/missed_minor/0/false/",
        empty,
        "gap",
    )
    refuse("opposition_required", "partial/kept/none/1/true/")
    refuse("opposition_missing_error", "partial/kept/missed_material/0/false/")
    refuse(
        "opposition_extra_error",
        "partial/kept/uncertain/0/false/missed_counterevidence",
    )
    refuse("points_unsupported", "unsupported/kept/uncertain/1/false/")
    refuse("points_critical_error", low + "reversal")
    refuse("points_retained_zero", "partial/kept/uncertain/0/true/")
    refuse("points_partial", "partial/kept/uncertain/2/false/")
    refuse("points_lost_limits", "complete/lost/uncertain/2/true/")
    refuse("points_missed_minor", "complete/kept/missed_minor/2/true/")
    refuse("alignment_stable_gap", low, (t, "", c))
    refuse("alignment_false_gap", low, align="gap")
    refuse("alignment_missing_gap", low, (t, "", ""), "shift")
    refuse("citation_target", high, (t + wrong, b, c))
    refuse("citation_sibling", high, (t, b + labels[1][1], c))
    refuse("citation_target", high + "reversal", (wrong, b, c))

    # Check the inverse opposition error where the rubric has no contrary item.
    raw = json.loads(p.body)
    raw["rubric"][0]["contrary"] = []
    p = replace(p, body=json.dumps(raw))
    schema = r6.payload(p.body)["text"]["format"]["schema"]
    refuse("opposition_unexpected", low)
