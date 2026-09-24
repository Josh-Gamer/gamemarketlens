"""Revalidate typed originals and the bounded critic opinion at public boundaries."""

from __future__ import annotations

from typing import TYPE_CHECKING

from game_market_intel.research_reports.joint_metadata_originals import (
    validate_metadata_originals,
)
from game_market_intel.research_reports.joint_projection import project_joint_source
from game_market_intel.research_reports.opencritic_evidence import OPINION_PREFIX

if TYPE_CHECKING:
    from game_market_intel.research_reports.joint_report import JointReportExport


def validate_joint_originals(value: JointReportExport) -> None:
    validate_metadata_originals(value)
    scope = value.descriptor.scope
    uses = {use.stream: use for use in scope.use_versions}
    sources = {source.stream: source for source in value.report.source_records}
    supplement = value.descriptor.steam_supplement
    if supplement is not None:
        source = sources.get("steam_store")
        if (
            source is None
            or source.content_sha256 != supplement.content_sha256
            or source.retrieved_at != supplement.received_at
            or source.provider_source_id != str(supplement.steam_app_id)
            or source.attribution != "Steam Store — user-supplied public product page"
        ):
            raise ValueError(
                "Supplement provenance differs from its acquired evidence."
            )
        outcome = next(row for row in value.outcomes if row.stream == "steam_store")
        if (
            outcome.disposition != "acquired"
            or outcome.attempt_count != 0
            or outcome.authorized_dispatch_count != 0
            or outcome.observed_response_count != 0
        ):
            raise ValueError("A browser supplement cannot claim Store HTTP collection.")
    elif any(
        source.attribution == "Steam Store — user-supplied public product page"
        for source in sources.values()
    ):
        raise ValueError("Browser input provenance is required.")
    for stream, snapshot in (
        (
            "opencritic",
            value.critic_evidence.projection if value.critic_evidence else None,
        ),
        ("itad", value.pricing),
    ):
        if snapshot is None:
            continue
        source = next(row for row in sources.values() if row.stream == stream)
        projected = project_joint_source(
            scope,
            source.stream,
            snapshot,
            uses[source.stream],
            synthetic=source.synthetic,
        )
        retained = tuple(
            fact for fact in value.report.structured_facts if fact.stream == stream
        )
        if source != projected.source or retained != projected.facts:
            raise ValueError("Typed source originals differ from joint evidence.")
    opinions = tuple(
        claim
        for claim in value.report.report_claims
        if claim.classification == "analysis_inference"
    )
    selection = value.critic_evidence.selection if value.critic_evidence else None
    if selection is None or selection.opinion is None:
        if opinions:
            raise ValueError("An opinion has no selected critic evidence.")
    elif (
        len(opinions) != 1
        or opinions[0].statement != OPINION_PREFIX + selection.opinion
        or opinions[0].fact_ids != selection.opinion_fact_ids
    ):
        raise ValueError("The critic opinion differs from its selected excerpts.")
