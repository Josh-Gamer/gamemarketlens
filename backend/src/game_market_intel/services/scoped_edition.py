"""Apply a scoped verdict while retaining all other checked reading positions."""

from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import remaining_passages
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
    targets = remaining_passages.TARGETS.get(
        number, scope.AIRPORT if number == 114 else scope.CRITICS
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
        or selected.keys() != targets.keys()
        or review["decisions"].keys() != targets.keys()
        or review["locations"].keys() != targets.keys()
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
            or item["credit"] != row["reader_visible_source_credit"]
            or item["evidence"] != row["support"]
            or item["section"] != locations[key].get("section")
        ):
            raise ValueError("Retained text, source credit or citation differs.")
        published[key] = {**row, "section": item["section"]}
    if {
        k for k, loc in locations.items() if loc["action"] == "retain"
    } != published.keys():
        raise ValueError("The final text and disposition disagree.")
    # A target removed by the correction must not orphan another paragraph's
    # earlier duplicate decision. An unfounded merge prevents release.
    for key, place in locations.items():
        if place["action"] == "duplicate":
            destination = published.get(place["retained"])
            source = material["units"][key]
            if destination is None or (
                destination["section"] != place["section"]
                or destination["support"] != source["support"]
                or destination["contrary"] != source["contrary"]
            ):
                raise ValueError("Duplicate has no matching retained citation.")
    # Preserve the order of the original content inside each publication chapter.
    ordered = {k: published[k] for k in material["units"] if k in published}
    return (
        {"baseline": {lang: material["baseline"]}, "candidate": {lang: ordered}},
        {"final": {lang: {**old, "locations": locations, "decisions": decisions}}},
    )
