"""Retain typed metadata qualifiers and reproduce their fact projections."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from game_market_intel.research_reports.joint_projection import project_joint_source
from game_market_intel.sources.igdb_game_profile import (
    IgdbProjectionScopeEvent,
    ProjectedIgdbGameProfile,
)
from game_market_intel.sources.wikidata_game_profile import ProjectedWikidataGameProfile

if TYPE_CHECKING:
    from game_market_intel.research_reports.joint_report import JointReportExport


def validate_metadata_originals(value: JointReportExport) -> None:
    sources = {source.stream: source for source in value.report.source_records}
    uses = {use.stream: use for use in value.descriptor.scope.use_versions}
    projections: list[ProjectedIgdbGameProfile | ProjectedWikidataGameProfile] = []
    igdb, wd = value.igdb_projection, value.wikidata_projection
    if ("igdb" in sources) != (igdb is not None) or (
        ("wikidata" in sources) != (wd is not None)
    ):
        raise ValueError("Missing typed joint metadata projection.")
    if igdb is not None:
        projections.append(
            ProjectedIgdbGameProfile(
                source_game_id=igdb.source_game_id,
                title=igdb.canonical_title,
                canonical_url=igdb.canonical_url,
                retrieved_at=sources["igdb"].retrieved_at,
                content_text=json.dumps(igdb.canonical_dict(), ensure_ascii=False),
                structured_projection=igdb,
                # Joint facts exclude the old one-source/truncation limitation drafts.
                # Retained projection_limitations remain the source of disclosures.
                limitation_events=(IgdbProjectionScopeEvent(),),
            )
        )
    if wd is not None:
        projections.append(
            ProjectedWikidataGameProfile(
                qid=wd.qid,
                title=wd.canonical_title,
                title_language=wd.canonical_title_language,
                canonical_url=wd.canonical_url,
                retrieved_at=sources["wikidata"].retrieved_at,
                content_text=json.dumps(wd.canonical_dict(), ensure_ascii=False),
                structured_projection=wd,
                limitation_events=(),
                title_candidates=(wd.canonical_title,),
            )
        )
    for projection in projections:
        stream = (
            "igdb" if isinstance(projection, ProjectedIgdbGameProfile) else "wikidata"
        )
        source = next(row for row in sources.values() if row.stream == stream)
        result = project_joint_source(
            value.descriptor.scope,
            source.stream,
            projection,
            uses[source.stream],
            synthetic=source.synthetic,
        )
        retained = tuple(
            fact for fact in value.report.structured_facts if fact.stream == stream
        )
        if source != result.source or retained != result.facts:
            raise ValueError("Metadata qualifiers differ from their joint facts.")
