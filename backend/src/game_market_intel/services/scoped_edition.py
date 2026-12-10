"""Apply a scoped verdict while retaining all other checked reading positions."""

from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    attribution_finals,
    literal_feedback,
    passage_vote,
    qualified_feedback,
    remaining_passages,
    save_feedback_final,
)
from game_market_intel.research_reports.quality_pair import (
    scoped_passage_finals as scope,
)
from game_market_intel.research_reports.quality_pair.scoped_reading_manifest import (
    SETTLED,
)

from .paired_report_study import ReportData


def corrected_edition(
    final: scope.Final, material: ReportData, review: ReportData
) -> tuple[ReportData, ReportData]:
    lang = final.node.language
    if lang is None:
        raise ValueError("A language final is required.")
    selected = material["selected"]
    number = final.node.ordinal
    targets = (
        {save_feedback_final.KEY}
        if final
        in (
            save_feedback_final.FINAL,
            qualified_feedback.FINAL,
            literal_feedback.FINAL,
        )
        else set(attribution_finals.targets(number))
        if number in attribution_finals.FINALS
        else set(
            remaining_passages.TARGETS.get(
                number, scope.AIRPORT if number == 114 else scope.CRITICS
            )
        )
    )
    parent = remaining_passages.PRECEDING.get(number)
    prior_number, prior_response = (
        (parent, SETTLED[parent][1])
        if parent is not None
        else (final.previous, final.observation)
    )
    old = material["first_final"]
    if (
        old["locations"].keys() != material["units"].keys()
        or selected.keys() != targets
        or review["decisions"].keys() != targets
        or review["locations"].keys() != targets
        or review["errors"]
        or review["old_final"] != prior_number
        or review["old_response_sha256"] != prior_response
    ):
        raise ValueError("Scoped ballot differs from the settled language final.")
    locations = {**old["locations"], **review["locations"]}
    decisions = {**old["decisions"], **review["decisions"]}
    published = {k: v for k, v in material["published"].items() if k not in targets}
    for key, item in review["retained"].items():
        row = selected[key]
        if (
            item["text"] != row["draft"]
            or item["sha256"] != canonical_sha256(row["draft"])
            or item["credit"] != row.get("reader_visible_source_credit")
            or item["evidence"] != row["support"]
            or item["section"] != locations[key].get("section")
        ):
            raise ValueError("Retained text, source credit or citation differs.")
        published[key] = {**row, "section": item["section"]}
    if {
        k for k, loc in locations.items() if loc["action"] == "retain"
    } != published.keys():
        raise ValueError("The final text and disposition disagree.")
    if number in attribution_finals.FINALS:
        for key in targets:
            if locations[key]["action"] == "duplicate":
                locations[key] = {
                    **locations[key],
                    "reading_sha256": passage_vote.duplicate_reading_digest(
                        selected[key]
                    ),
                }
    passage_vote.check_duplicate_destinations(material["units"], published, locations)
    # Preserve the order of the original content inside each publication chapter.
    ordered = {k: published[k] for k in material["units"] if k in published}
    return (
        {"baseline": {lang: material["baseline"]}, "candidate": {lang: ordered}},
        {"final": {lang: {**old, "locations": locations, "decisions": decisions}}},
    )
