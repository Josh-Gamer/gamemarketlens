"""Reopen this cohort's immutable inputs through normal owner-scoped services."""

from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from typing import cast
from uuid import UUID

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    cohort_manifest,
    cohort_trial,
    openttd_manifest,
    openttd_trial,
    saved_manifest,
    saved_trial,
)
from game_market_intel.research_reports.quality_pair.saved_estimate import (
    EstimateReviewGrant,
)
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY
from game_market_intel.research_reports.strategy_inputs import (
    StrategyRequest,
    StrategySelection,
    build_bundle,
)
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)

from .owned_report_translation import TranslationUnitOfWork
from .owned_strategy import OwnedStrategyService, StrategyUnitOfWork
from .paired_report_study import Flow, PairedReportStudy, ReportData


def resume(
    study: PairedReportStudy,
    sample: cohort_manifest.Sample,
    owner: UUID,
    deadline: datetime,
    lookup: OpenAIResponseLookup,
    authorize: Callable[[], None],
    editions: ReportData,
    ordinal: int,
    *,
    preview: bool,
) -> Flow:
    authorize()
    now = datetime.now(UTC)
    with study.factory(owner) as tx:
        ledger = tx.paired_followup
        prior = ledger.history(study.node_for(sample.previous_review))
        current = prior if preview else ledger.history(study.node_for(ordinal))
        report = current.report_id
        if (
            not report
            or sha256(report.encode()).hexdigest() != sample.report_hash
            or current.owner != owner
            or prior.owner != owner
            or prior.report_id != report
            or not prior.stopped
            or (not preview and (current.stopped or current.deadline != deadline))
            or now >= deadline
            or [p.ordinal for p in prior.parents] != [n.ordinal for n in sample.shared]
            or any(p.verdict != "usable" for p in prior.parents)
            or canonical_sha256(
                [[p.ordinal, p.request, p.observation, p.parsed] for p in prior.parents]
            )
            != sample.receipts_sha256
        ):
            raise ValueError(
                "The owned original, common receipts or accounting window differs."
            )
        data = cast(TranslationUnitOfWork, tx)
        snapshot = data.automatic_reports.read_active_snapshot(report, shared_read=True)
        english = (
            None
            if sample == cohort_manifest.FACTORIO
            else data.report_translation.read_snapshot(
                report, language="en", shared_read=True
            )
        )
        grants = (
            ledger.fixed_research_policy(39, POSTREVIEW_POLICY)
            .model_plan(owner, now)
            .source_grants
        )
    raw = snapshot.validate().report_json_bytes
    if sha256(raw).hexdigest() != sample.original:
        raise ValueError("Saved comparison input differs.")
    original = JointReportExport.model_validate_json(raw)
    presentation = None
    if sample != cohort_manifest.FACTORIO:
        expected = (
            saved_manifest.ENGLISH
            if sample == cohort_manifest.VALLEY
            else openttd_manifest.ENGLISH
        )
        if english is None or sha256(english.payload).hexdigest() != expected:
            raise ValueError("Saved English edition differs.")
        presentation = english.validate(raw).presentation

    if sample == cohort_manifest.VALLEY:
        service = OwnedStrategyService(
            cast(Callable[[UUID], StrategyUnitOfWork], study.factory)
        )
        view = service.read(owner, report)
        if (
            view.original != raw
            or not isinstance(view.saved, SavedSemanticResearch)
            or not view.saved_receipt
            or view.saved_receipt.artifact_sha256 != saved_manifest.ANALYSIS
            or presentation is None
        ):
            raise ValueError("Saved strategy or commercial source binding differs.")
        previous = saved_trial.run(
            original,
            view.saved.artifact,
            presentation,
            now,
            editions,
            EstimateReviewGrant(owner, report, deadline),
        )
    else:
        request = StrategyRequest(
            purpose=(
                f"Evaluate supported content and repetition in {sample.title} "
                "reader editions"
            ),
            platform="Windows",
            region="US",
            as_of=original.report.generated_at,
            selections=(
                StrategySelection(
                    report_id=report,
                    original_sha256=sample.original,
                    role="target",
                    selection_reason=(
                        "Same saved game and source evidence for both workflows"
                    ),
                ),
            ),
        )
        bundle = build_bundle(request, {report: raw}, tuple(grants), now=now)
        allowed = {
            e.evidence_id
            for e in bundle.evidence
            if e.model_allowed and e.web_allowed and e.pdf_allowed
        }
        if len(allowed) != (38 if sample == cohort_manifest.FACTORIO else 26) or any(
            f"e-0-{f.fact_id}" not in allowed
            for f in original.report.structured_facts
            if f.model_eligible
        ):
            raise ValueError("Source grants no longer cover the approved material.")
        previous = openttd_trial.run(
            original,
            bundle,
            presentation,
            now,
            editions,
            factorio=sample == cohort_manifest.FACTORIO,
        )
    answers = [
        study.receipt_answer(node, row, deadline, lookup, authorize)
        for node, row in zip(sample.shared, prior.parents, strict=True)
    ]
    authorize()
    # The closed SC97 manifest binds its original request hashes and reader credits.
    return cohort_trial.run(
        sample, previous, answers, original, editions, replay_sc97=True
    )
