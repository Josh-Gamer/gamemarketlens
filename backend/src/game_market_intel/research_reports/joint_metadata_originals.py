"""Retain typed metadata qualifiers and reproduce their fact projections."""

from __future__ import annotations

import json
from datetime import datetime
from typing import TYPE_CHECKING

from game_market_intel.research_reports.joint_projection import project_joint_source
from game_market_intel.sources.igdb_critic_identity import CriticBoundIgdbProfile
from game_market_intel.sources.igdb_edition_profile import EditionBoundIgdbProfile
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileProjectionV1,
    IgdbProjectionScopeEvent,
    ProjectedIgdbGameProfile,
)
from game_market_intel.sources.wikidata_game_profile import ProjectedWikidataGameProfile

if TYPE_CHECKING:
    from game_market_intel.research_reports.joint_report import JointReportExport


def _igdb_original(
    profile: IgdbGameProfileProjectionV1,
    retrieved_at: datetime,
    parent: IgdbGameProfileProjectionV1 | None = None,
) -> CriticBoundIgdbProfile:
    selected = CriticBoundIgdbProfile(
        source_game_id=profile.source_game_id,
        title=profile.canonical_title,
        canonical_url=profile.canonical_url,
        retrieved_at=retrieved_at,
        content_text=json.dumps(profile.canonical_dict(), ensure_ascii=False),
        structured_projection=profile,
        # Joint facts exclude legacy limitation drafts, while retaining disclosures.
        limitation_events=(IgdbProjectionScopeEvent(),),
        steam_app_id=None,
    )
    if parent is None:
        return selected
    return EditionBoundIgdbProfile(
        source_game_id=selected.source_game_id,
        title=selected.title,
        canonical_url=selected.canonical_url,
        retrieved_at=selected.retrieved_at,
        content_text=selected.content_text,
        structured_projection=selected.structured_projection,
        limitation_events=selected.limitation_events,
        steam_app_id=None,
        base_profile=_igdb_original(parent, retrieved_at),
    )


def validate_metadata_originals(value: JointReportExport) -> None:
    sources = {source.stream: source for source in value.report.source_records}
    uses = {use.stream: use for use in value.descriptor.scope.use_versions}
    projections: list[ProjectedIgdbGameProfile | ProjectedWikidataGameProfile] = []
    igdb, wd = value.igdb_projection, value.wikidata_projection
    if ("igdb" in sources) != (igdb is not None) or (
        ("wikidata" in sources) != (wd is not None)
    ):
        raise ValueError("Missing typed joint metadata projection.")
    parent = value.edition_base_projection
    expected_parent = (
        igdb is not None and value.descriptor.scope.edition_base is not None
    )
    if expected_parent != (parent is not None):
        raise ValueError("Missing or unbound base-game metadata projection.")
    if igdb is not None:
        projections.append(_igdb_original(igdb, sources["igdb"].retrieved_at, parent))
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
