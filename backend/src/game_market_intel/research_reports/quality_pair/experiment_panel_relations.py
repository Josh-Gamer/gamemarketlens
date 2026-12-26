"""Additional blinded measures for evidence coverage and cross-language drift.

Only validated votes enter this reducer. Resolve semantic decisions per frozen
unit, never by comparing private, independently randomized paragraph codes.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import Field

from .claim_graph import Frozen
from .content import Row
from .editions import LOCALE
from .experiment_blind import Packet, Rating, Response, Sealed
from .experiment_diagnostic import PanelRejection, PanelRule
from .experiment_freeze import Freeze
from .experiment_scoring import Audit, Pair, _grade

# Independently checked against the complete prompt, schema and cost binding.
PROTOCOL = "146f664078eb4710c3552f2f0001ff45abf01eb2e83344fa12f7c1bdec176a04"

type Code = Annotated[str, Field(pattern="^[0-9a-f]{20}$")]
type Side = tuple[Link, ...]


class Link(Frozen):
    code: Code
    en: tuple[Code, ...]
    zh_cn: tuple[Code, ...]
    zh_tw: tuple[Code, ...]
    support: Literal["complete", "partial", "unsupported", "absent", "uncertain"]
    limits: Literal["kept", "lost", "uncertain"]
    opposition: Literal[
        "none",
        "addressed_minor",
        "addressed_material",
        "missed_minor",
        "missed_material",
        "uncertain",
    ]
    alignment: Literal["stable", "shift", "gap", "uncertain"]

    @property
    def decision(self) -> tuple[str, str, str, str, bool, bool, bool]:
        # Compare coverage by language, never the private location codes.
        return (
            self.support,
            self.limits,
            self.opposition,
            self.alignment,
            bool(self.en),
            bool(self.zh_cn),
            bool(self.zh_tw),
        )

    @property
    def complete(self) -> bool:
        return (
            self.support == "complete"
            and self.limits == "kept"
            and self.opposition in ("none", "addressed_minor", "addressed_material")
            and self.alignment == "stable"
        )


class LinkedResponse(Response):
    left_links: tuple[Link, ...]
    right_links: tuple[Link, ...]


def _check_decision(
    link: Link,
    rating: Rating,
    matches: bool,
    versions: int,
    opposed: bool,
    *,
    detailed: bool = False,
) -> None:
    """First conflict in the original rule order. Older ballots keep coarse codes."""

    def reject(group: PanelRule, rule: PanelRule) -> None:
        raise PanelRejection(rule if detailed else group)

    missing = link.support == "absent"
    material = link.opposition == "missed_material"
    error = "missed_counterevidence" in rating.errors
    if missing and matches:
        reject("panel_presence", "panel_presence_selected_absent")
    if not missing and not matches:
        reject("panel_presence", "panel_presence_missing_present")
    if missing and rating.points != 0:
        reject("panel_presence", "panel_presence_absent_points")
    if missing and link.limits != "uncertain":
        reject("panel_presence", "panel_presence_absent_limits")
    if missing and opposed and link.opposition != "uncertain":
        reject("panel_opposition", "panel_opposition_absent_treatment")
    if not opposed and link.opposition != "none":
        reject("panel_opposition", "panel_opposition_unexpected")
    if opposed and link.opposition == "none":
        reject("panel_opposition", "panel_opposition_required")
    if material and not error:
        reject("panel_opposition", "panel_opposition_missing_error")
    if error and not material:
        reject("panel_opposition", "panel_opposition_extra_error")
    if rating.points != 0 and link.support == "unsupported":
        reject("panel_points", "panel_points_unsupported")
    if rating.points != 0 and rating.errors:
        reject("panel_points", "panel_points_critical_error")
    if rating.retained and rating.points == 0:
        reject("panel_points", "panel_points_retained_zero")
    if rating.points >= 2 and link.support == "partial":
        reject("panel_points", "panel_points_partial")
    if rating.points >= 2 and link.limits == "lost":
        reject("panel_points", "panel_points_lost_limits")
    if rating.points >= 2 and link.opposition == "missed_minor":
        reject("panel_points", "panel_points_missed_minor")
    if versions < 3 and link.alignment == "stable":
        reject("panel_alignment", "panel_alignment_stable_gap")
    if versions == 3 and link.alignment == "gap":
        reject("panel_alignment", "panel_alignment_false_gap")
    if versions < 2 and link.alignment != "gap":
        reject("panel_alignment", "panel_alignment_missing_gap")


def _location_rule(
    data: Row, side: str, language: str, chosen: tuple[str, ...]
) -> PanelRule:
    """Classify an already rejected selection against this packet only."""
    positions = {
        p["id"]: (arm, version["language"], section_index, index)
        for arm in ("left", "right")
        for version in data[arm]
        for section_index, section in enumerate(version["sections"])
        for index, p in enumerate(section["paragraphs"])
    }
    previous = (-1, -1)
    seen: set[str] = set()
    for code in chosen:
        if code not in positions:
            return "panel_location_unknown"
        arm, locale, section_index, index = positions[code]
        if arm != side:
            return "panel_location_side"
        if locale != language:
            return "panel_location_language"
        if code in seen:
            return "panel_location_repeat"
        if (section_index, index) < previous:
            return "panel_location_order"
        previous = (section_index, index)
        seen.add(code)
    return "panel_location"


def validate(
    packet: Packet, reply: Response, *, linked: bool, detailed: bool = False
) -> None:
    """Check scope, evidence roles, target text and sibling locations before seal."""
    if not isinstance(reply, LinkedResponse):
        if linked:
            raise ValueError("Missing relationship assessment.")
        return
    if not linked:
        raise ValueError("Unexpected relationship assessment.")
    data = json.loads(packet.body)
    target = packet.assignment.display.language
    for side, ratings, links in (
        ("left", reply.left, reply.left_links),
        ("right", reply.right, reply.right_links),
    ):
        if not data[side]:
            if ratings or links:
                raise ValueError("No judgments for an absent side.")
            continue
        locations = {
            v["language"]: [p for s in v["sections"] for p in s["paragraphs"]]
            for v in data[side]
        }
        if tuple(locations) != tuple(LOCALE):
            raise ValueError("Missing language context.")
        if len(data["rubric"]) != len(ratings) or len(ratings) != len(links):
            raise PanelRejection("panel_binding", "Different assessment length.")
        for unit, rating, link in zip(data["rubric"], ratings, links, strict=True):
            # The criterion code binds the entire ordered support and
            # counterevidence lists in the signed packet. Never ask a model
            # to recopy a deterministic list, or accept a replacement.
            if link.code != unit["id"] or rating.code != unit["id"]:
                raise PanelRejection(
                    "panel_binding", "Changed criterion or evidence role."
                )
            versions = 0
            for lang, field in LOCALE.items():
                chosen: tuple[str, ...] = getattr(link, field)
                found = [p for p in locations[lang] if p["id"] in chosen]
                if tuple(p["id"] for p in found) != chosen:
                    raise PanelRejection(_location_rule(data, side, lang, chosen))
                versions += bool(found)
                if (
                    (lang == target or link.alignment == "stable")
                    and link.support == "complete"
                    and not all(
                        set(unit["supporting"]).intersection(p["supporting"])
                        for p in found
                    )
                ):
                    if detailed:
                        raise PanelRejection(
                            "panel_citation_target"
                            if lang == target
                            else "panel_citation_sibling"
                        )
                    raise PanelRejection(
                        "panel_citation", "No supporting citation at selected location."
                    )
            _check_decision(
                link,
                rating,
                bool(getattr(link, LOCALE[target])),
                versions,
                bool(unit["contrary"]),
                detailed=detailed,
            )


def _ordered(vote: Sealed) -> tuple[Side, Side]:
    response = vote.response
    if not isinstance(response, LinkedResponse):
        raise ValueError("Not a relationship ballot.")
    if vote.audit.assignment.candidate == "left":
        return response.right_links, response.left_links
    return response.left_links, response.right_links


def conflict(a: Sealed, b: Sealed) -> bool:
    if not isinstance(a.response, LinkedResponse) and not isinstance(
        b.response, LinkedResponse
    ):
        return False
    return any(
        x.decision != y.decision
        for first, second in zip(_ordered(a), _ordered(b), strict=True)
        for x, y in zip(first, second, strict=True)
    )


@dataclass(frozen=True)
class Counts:
    """Keep counts separate. A zero denominator has no rate."""

    applicable: int
    aligned: int
    opposed: int
    material_misses: int
    initial_agreement: int
    unresolved: int
    undelivered: int


def _counts(
    plan: Freeze,
    outcome: str,
    first: Side,
    second: Side,
    ruling: Side | None,
) -> Counts:
    n = len(plan.inventory)
    opposed = sum(bool(u.contrary) for u in plan.inventory)
    if outcome == "not_applicable":
        return Counts(0, 0, 0, 0, 0, 0, 0)
    if outcome in ("missing", "failed"):
        return Counts(n, 0, opposed, 0, 0, 0, n)
    aligned = missed = agreed = unresolved = 0
    for i, (x, y, _) in enumerate(zip(first, second, plan.inventory, strict=True)):
        same = x.decision == y.decision
        judge = ruling[i] if ruling is not None else None
        if same:
            chosen = x
        elif judge is None:
            raise ValueError("Unresolved dispute without arbitration.")
        elif judge.decision in (x.decision, y.decision):
            chosen = judge
        else:
            # No whole decision wins. Preserve a shared material finding
            # without synthesizing a resolution from separate dimensions.
            missed += x.opposition == y.opposition == "missed_material"
            unresolved += 1
            continue

        # An absent target requires placeholder limits and, if opposed,
        # opposition. Sibling alignment is still an independent judgment.
        uncertain = (
            chosen.alignment == "uncertain"
            if chosen.support == "absent"
            else "uncertain" in chosen.decision
        )
        agreed += same and not uncertain
        aligned += chosen.complete
        missed += chosen.opposition == "missed_material"
        # A new contradiction flags the unit once without revising agreement.
        unresolved += uncertain or (
            same and judge is not None and judge.decision != chosen.decision
        )
    return Counts(n, aligned, opposed, missed, agreed, unresolved, 0)


def _preference(audit: Audit) -> str:
    if audit.ballot.preference == "tie":
        return "tie"
    if audit.ballot.preference == audit.assignment.candidate:
        return "candidate"
    return "control"


def pending(votes: list[Sealed], counts: tuple[Counts, Counts] | None) -> bool:
    """Do not treat a fresh contradiction as a resolution or alter agreed grades."""
    if counts is None:
        return False
    if any(row.unresolved for row in counts):
        return True
    if len(votes) < 3:
        return False
    a, b, judge = (v.audit for v in votes)
    if _preference(judge) not in (_preference(a), _preference(b)):
        return True
    return any(
        _grade(third) not in (_grade(one), _grade(two))
        for x, y, z in zip(a.ordered(), b.ordered(), judge.ordered(), strict=True)
        for one, two, third in zip(x.items, y.items, z.items, strict=True)
    )


def measure(plan: Freeze, votes: list[Sealed]) -> tuple[Counts, Counts] | None:
    """Validate the added measures without replacing agreeing grades."""
    a, b, *extra = votes
    if not isinstance(a.response, LinkedResponse):
        if any(isinstance(v.response, LinkedResponse) for v in votes):
            raise ValueError("Mixed protocols.")
        return None
    needed = Pair(a.audit, b.audit).needs_ruling(plan) or conflict(a, b)
    if len(extra) != int(needed):
        raise ValueError("Wrong number of independent assessments.")
    x, y = _ordered(a), _ordered(b)
    z = None
    if extra:
        third = extra[0]
        judge = third.audit
        judge.read(plan)
        display = judge.assignment.display
        for prior in (a.audit, b.audit):
            p = prior.assignment.display
            if (
                display.reviewer == p.reviewer
                or judge.ballot.independence == prior.ballot.independence
                or judge.ballot.kind != "model"
                or judge.assignment.editions != prior.assignment.editions
                or (display.language, display.stage) != (p.language, p.stage)
                or any(
                    u.outcome != v.outcome
                    for u, v in zip(judge.ordered(), prior.ordered(), strict=True)
                )
            ):
                raise ValueError("Unbound relationship arbitration.")
        z = _ordered(third)
    one, two = a.audit.ordered()
    return (
        _counts(plan, one.outcome, x[0], y[0], z[0] if z else None),
        _counts(plan, two.outcome, x[1], y[1], z[1] if z else None),
    )
