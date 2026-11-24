"""Resolve sources only from the immutable original named by this queue command."""

from __future__ import annotations

import hashlib
from uuid import UUID

from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.research_reports.joint_contract import (
    JointDescriptor,
    JointStop,
    SourceOutcome,
)
from game_market_intel.research_reports.joint_projection import (
    JointCollected,
    project_joint_source,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.report_history_records import OwnedAutomaticReportDetail


def immutable_sources(
    stored: StoredProductCommand,
    descriptor: JointDescriptor,
    outcomes: tuple[SourceOutcome, ...],
    *,
    synthetic: bool | None,
    owner: UUID | None,
    parent: OwnedAutomaticReportDetail | None,
) -> tuple[JointCollected, ...]:
    command = stored.command
    if (
        not isinstance(command, ReportJobCommand)
        or descriptor.scope != command.identity.scope
    ):
        raise JointStop("identity_conflict")
    if parent is not None:
        ref = command.parent
        if (
            ref is None
            or owner is None
            or parent.report.owner_user_id != owner
            or parent.report.report_id != ref.report_id
            or parent.report.report_family != "joint_game_evidence"
            or parent.json_sha256 != ref.original_sha256
            or hashlib.sha256(parent.report_json_bytes).hexdigest()
            != ref.original_sha256
        ):
            raise JointStop("identity_conflict")
        original = JointReportExport.model_validate_json(parent.report_json_bytes)
        if (
            original.report.report_id != ref.report_id
            or original.descriptor.scope != command.identity.scope
            or original.presentation is not None
            or original.reader_language is not None
        ):
            raise JointStop("identity_conflict")
        records = {row.stream: row for row in original.report.source_records}
        sites = {row.stream: row for row in original.official_site_records}
        found = []
        for row in outcomes:
            source = records.get(row.stream)
            if (
                row.disposition != "acquired"
                or source is None
                or (synthetic is not None and source.synthetic != synthetic)
            ):
                continue
            found.append(
                JointCollected(
                    source=source,
                    facts=tuple(
                        f
                        for f in original.report.structured_facts
                        if f.source_id == source.source_id
                    ),
                    partial=row.coverage == "partial",
                    limitations=row.limitations,
                    received=row.received_count,
                    excluded=row.excluded_count,
                    critic=original.critic_evidence.projection
                    if row.stream == "opencritic" and original.critic_evidence
                    else None,
                    prices=original.pricing if row.stream == "itad" else None,
                    igdb=original.igdb_projection if row.stream == "igdb" else None,
                    edition_base=original.edition_base_projection
                    if row.stream == "igdb"
                    else None,
                    wikidata=original.wikidata_projection
                    if row.stream == "wikidata"
                    else None,
                    steam_purchase=original.steam_purchase
                    if row.stream == "steam_store"
                    else None,
                    official_site_record=(
                        sites.get(row.stream)
                        if row.stream in ("igdb", "steam_store")
                        else None
                    ),
                )
            )
        return tuple(found)
    if stored.steam_projection is None:
        return ()
    prepared = stored.steam_projection.prepared()
    use = next(
        (u for u in descriptor.scope.use_versions if u.stream == "steam_store"), None
    )
    if use is None or not (use.storage and use.display and use.export):
        raise JointStop("use_policy")
    return (
        project_joint_source(
            descriptor.scope,
            "steam_store",
            prepared.projection,
            use,
            synthetic=bool(synthetic),
            supplement=prepared.provenance,
        ),
    )
