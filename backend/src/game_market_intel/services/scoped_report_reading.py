"""Rebuild a closed comparison from its original and settled review receipts."""

from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from typing import cast
from uuid import UUID

from game_market_intel.publication.study_reading import (
    StudyArm,
    StudyReading,
    project_reading,
)
from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    scoped_passage_finals as scope,
)
from game_market_intel.research_reports.quality_pair.scoped_reading_manifest import (
    SETTLED,
)
from game_market_intel.research_reports.quality_review_manifest import (
    OWNER_SHA256,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.storage.report_history_snapshot import (
    validated_originals,
)

from .owned_report_translation import TranslationUnitOfWork
from .paired_followup_study import PairedFollowupStudy
from .paired_report_study import ReportData, advance
from .scoped_final_study import ScopedFinalStudy


def corrected_edition(
    final: scope.Final, material: ReportData, review: ReportData
) -> tuple[ReportData, ReportData]:
    lang = final.node.language
    if lang is None:
        raise ValueError("A language final is required.")
    selected = material["selected"]
    targets = scope.AIRPORT if final.node.ordinal == 114 else scope.CRITICS
    old = material["first_final"]
    if (
        old["locations"].keys() != material["units"].keys()
        or selected.keys() != targets.keys()
        or review["decisions"].keys() != targets.keys()
        or review["locations"].keys() != targets.keys()
        or review["errors"]
        or review["old_final"] != final.previous
        or review["old_response_sha256"] != final.observation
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


@validated_originals()
def rebuild_pair(
    study: PairedFollowupStudy,
    owner: UUID,
    ordinal: int,
    deadline: datetime,
    lookup: OpenAIResponseLookup,
    authorize: Callable[[], None],
) -> tuple[bytes, StudyReading, StudyReading, datetime]:
    authorize()
    final = scope.BY_ORDINAL[ordinal]
    lang = final.node.language
    if (
        lang not in ("en", "zh-CN", "zh-TW")
        or sha256(str(owner).encode()).hexdigest() != OWNER_SHA256
        or datetime.now(UTC) >= deadline
    ):
        raise ValueError("Comparison not available.")
    with study.factory(owner) as tx:
        history = tx.paired_followup.history(final.node)
        row = history.settled_self
        rid = history.report_id
        if (
            not rid
            or history.owner != owner
            or not history.stopped
            or not history.response_bound
            or history.parents
            or sha256(rid.encode()).hexdigest() != final.sample.report_hash
            or row is None
            or row.ordinal != ordinal
            or row.verdict != "usable"
            or row.next_ordinal is not None
            or (row.request, row.observation, row.parsed) != SETTLED[ordinal]
        ):
            raise ValueError("Closed comparison receipt differs.")
        snapshot = cast(
            TranslationUnitOfWork, tx
        ).automatic_reports.read_active_snapshot(rid, shared_read=True)
    raw = snapshot.validate().report_json_bytes
    if sha256(raw).hexdigest() != final.sample.original:
        raise ValueError("Original report differs.")
    original = JointReportExport.model_validate_json(raw)
    material: ReportData = {}
    flow = ScopedFinalStudy(study, original).initial_flow(
        owner,
        deadline,
        lookup,
        authorize,
        {},
        ordinal=ordinal,
        reading_material=material,
    )
    try:
        pending = next(flow)
        if pending.ordinal != ordinal or pending.packet.fingerprint != row.request:
            raise ValueError("Corrected ballot belongs to another request.")
        answer = study.receipt_answer(final.node, row, deadline, lookup, authorize)
        verdict, following, result = advance(flow, pending, answer, followup=True)
        if following is not None or verdict != row.verdict:
            raise ValueError("Corrected ballot did not finish.")
    finally:
        flow.close()
    editions, proof = corrected_edition(final, material, result["review"])
    root = canonical_sha256([scope.ROOT, SETTLED[ordinal]])

    def project(arm: StudyArm) -> StudyReading:
        return project_reading(
            original,
            final.sample.original,
            arm,
            cast(ReportLanguage, lang),
            editions,
            proof,
            material["units"],
            material["evidence"],
            study_root=root,
        )

    baseline, candidate = project("baseline"), project("candidate")
    authorize()
    if datetime.now(UTC) >= material["retain_until"]:
        raise ValueError("Comparison expired during replay.")
    return raw, baseline, candidate, material["retain_until"]
