"""Server-only statistics for the inherited cell in a complete review seal."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict

from .editions import LOCALE
from .experiment_panel_compact import INHERITING
from .experiment_panel_relations import Counts
from .experiment_rounds import CitedPanel, DispatchPanel, Progress, Result
from .experiment_scoring import Marks, Summary, _grade


def _side(
    first: Marks,
    second: Marks,
    scores: Summary,
    counts: Counts,
    resolved: bool,
) -> dict[str, object]:
    common = zip(first.items, second.items, strict=True)
    return {
        "outcome": scores.outcome,
        "points": scores.points if resolved else None,
        "denominator": scores.denominator,
        "retained": scores.retained if resolved else None,
        "important": scores.important,
        "dimensions": (
            {name: [n, d] for name, n, d in scores.dimensions} if resolved else None
        ),
        "errors": dict(sorted(Counter(scores.errors).items())) if resolved else None,
        "relations": asdict(counts),
        "graded_units": len(first.items),
        "initial_grade_agreement": sum(_grade(a) == _grade(b) for a, b in common),
    }


def _summary(result: Result) -> dict[str, object]:
    plan, pair, counts = result.inherited_plan, result.pair, result.relations
    if (
        plan is None
        or pair is None
        or counts is None
        or (pair.ruling is None and not result.relationship_dispute)
    ):
        raise ValueError("Missing adjudicated cell.")
    first, second = pair.first.ordered(), pair.second.ordered()
    alt = first[1].outcome
    if first[0].outcome != "delivered" or alt not in ("delivered", "partial", "failed"):
        raise ValueError("Invalid first delivery.")
    scores = pair.scores_if_resolved(plan)
    if scores is None:
        # Keep the original denominators and preferences without imputing grades.
        original, alternative, reverse = pair.first.read(plan)
        reverse |= pair.second.read(plan)[2]
        if pair.ruling is None:
            raise ValueError("Missing grade ruling.")
        reverse |= pair.ruling.adjudicator.read(plan)[2]
        status = "unresolved"
    else:
        original, alternative, reverse = scores
        status = "pending" if pair.review_pending else alt
    return {
        "game": 1,
        "stage": result.stage,
        "language": result.language,
        "status": status,
        "calls": 3,
        "arbitration": True,
        "grade_or_preference_dispute": pair.ruling is not None,
        "relationship_dispute": result.relationship_dispute,
        "review_pending": pair.review_pending,
        "reverse_preference": reverse,
        "resolved_scores": scores is not None,
        "original": _side(first[0], second[0], original, counts[0], scores is not None),
        "alternative": _side(
            first[1], second[1], alternative, counts[1], scores is not None
        ),
    }


def closure_fields(panel: DispatchPanel, final: Progress) -> dict[str, object]:
    """Only the final checkpoint may carry the single verified R4 projection."""
    if panel.batch.rules.review_protocol not in INHERITING:
        return {}
    if not isinstance(panel, CitedPanel) or panel.inherited is None:
        raise ValueError("Missing verified cell.")
    cell = panel.inherited
    expected = tuple(
        (selection.sample, stage, language)
        for stage in ("first_visible", "raw")
        for selection in panel.batch.selections
        for language in LOCALE
    )
    if (
        final.next_vote is not None
        or len(panel.cases) != 2
        or tuple((r.sample, r.stage, r.language) for r in final.results) != expected
        or final.results[0] != cell.result
        or any(r.inherited_plan is not None for r in final.results[1:])
    ):
        raise ValueError("Incomplete or repeated inherited review.")
    cell.check(panel.key, panel.cases[0])
    return {"cell_summary": _summary(cell.result)}
