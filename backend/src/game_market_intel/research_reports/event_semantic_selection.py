"""Project reviewed event meaning without altering retained candidates or review."""

from __future__ import annotations

from typing import TYPE_CHECKING

from game_market_intel.research_reports.news_events import NewsEventCandidate

if TYPE_CHECKING:
    from game_market_intel.research_reports.news_review import NewsSemanticDecision


def semantic_events(
    events: tuple[NewsEventCandidate, ...],
    decisions: tuple[NewsSemanticDecision, ...],
    excluded: frozenset[str],
) -> tuple[NewsEventCandidate, ...]:
    reviewed = {row.event_id: row for row in decisions}
    selected: dict[str, NewsEventCandidate] = {}
    for event in events:
        decision = reviewed[event.event_id]
        if (
            event.event_id in excluded
            or decision.status == "reject"
            or decision.subject_relevance != "supported"
            or (
                (event.relation == "none")
                != (decision.relation_support == "not_applicable")
            )
        ):
            continue
        if event.relation == "none" and not decision.standalone_supported:
            continue
        if decision.relation_support == "unsupported":
            if not decision.standalone_supported:
                continue
            # Only relationship metadata changes in this view. The reviewer must
            # explicitly support all unchanged wording without that relationship.
            event = event.model_copy(
                update={"relation": "none", "related_event_id": None}
            )
        selected[event.event_id] = event
    while True:
        closed = {
            key: event
            for key, event in selected.items()
            if event.related_event_id is None or event.related_event_id in selected
        }
        if closed.keys() == selected.keys():
            return tuple(closed.values())
        selected = closed
