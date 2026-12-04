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
    attribution_finals,
    remaining_passages,
    save_feedback_final,
)
from game_market_intel.research_reports.quality_pair import (
    scoped_passage_finals as scope,
)
from game_market_intel.research_reports.quality_pair.scoped_reading_manifest import (
    SETTLED as PREVIOUS_RECEIPTS,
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
from .scoped_edition import corrected_edition as corrected_edition
from .scoped_final_study import ScopedFinalStudy


@validated_originals()
def rebuild_pair(
    study: PairedFollowupStudy,
    owner: UUID,
    ordinal: int,
    deadline: datetime,
    lookup: OpenAIResponseLookup,
    authorize: Callable[[], None],
    wording: dict[str, str] | None = None,
) -> tuple[bytes, StudyReading, StudyReading, datetime]:
    authorize()
    narrowed = ordinal == save_feedback_final.FINAL.node.ordinal
    successor = (
        narrowed
        or ordinal in remaining_passages.FINALS
        or ordinal in attribution_finals.FINALS
    )
    final = (
        save_feedback_final.FINAL
        if narrowed
        else attribution_finals.FINALS.get(ordinal)
        or remaining_passages.FINALS.get(ordinal)
        or scope.BY_ORDINAL[ordinal]
    )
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
            or row.operation != final.node.operation
            or (
                not successor
                and (row.request, row.observation, row.parsed)
                != PREVIOUS_RECEIPTS[ordinal]
            )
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
    flow = ScopedFinalStudy(study, original, wording).initial_flow(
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
    if narrowed and set(result["review"]["retained"]) != {save_feedback_final.KEY}:
        raise ValueError("The narrowed feedback was not accepted for publication.")
    editions, proof = corrected_edition(final, material, result["review"])
    root = canonical_sha256(
        [
            save_feedback_final.ROOT
            if narrowed
            else attribution_finals.ROOT
            if ordinal in attribution_finals.FINALS
            else remaining_passages.ROOT
            if successor
            else scope.ROOT,
            (row.request, row.observation, row.parsed),
        ]
    )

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
