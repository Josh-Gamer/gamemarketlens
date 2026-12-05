"""Reopen this cohort's immutable inputs through normal owner-scoped services."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from typing import cast
from uuid import UUID

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    cohort_manifest,
    cohort_trial,
    first_edition_manifest,
    openttd_manifest,
    openttd_trial,
    remaining_editions,
    saved_manifest,
    saved_trial,
    valley_review_manifest,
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
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)

from .owned_report_translation import TranslationUnitOfWork
from .owned_strategy import OwnedStrategyService, StrategyUnitOfWork
from .paired_report_study import Flow, PairedReportStudy, ReportData


def require_metric_use(policy: UniformResearchPolicy, now: datetime) -> datetime | None:
    commercial = policy.gamalytic
    if commercial is None:
        raise ValueError("Commercial estimates are no longer admitted.")
    grant = commercial.permission
    if (
        not (grant.storage and grant.model_metrics and grant.display and grant.export)
        or (grant.expires_at is not None and now >= grant.expires_at)
        or (grant.retention_until is not None and now >= grant.retention_until)
    ):
        raise ValueError("Current commercial reading or review permission expired.")
    return min(
        (t for t in (grant.expires_at, grant.retention_until) if t), default=None
    )


def reading_retention(
    original: JointReportExport,
    saved: SavedSemanticResearch,
    policy: UniformResearchPolicy,
) -> datetime | None:
    bundle_source = saved.artifact.bundle
    if (
        not isinstance(bundle_source, NewsStrategyBundle)
        or not isinstance(bundle_source.base, CompetitionBundle)
        or bundle_source.commercial is None
        or policy.gamalytic is None
    ):
        raise ValueError("Different study reading custody.")
    # Only original, competition and the two commercial fields enter this
    # edition. A shorter retention grant also bounds the in-memory copy.
    limits = [
        *(u.retention_until for u in original.descriptor.scope.use_versions),
        *(r.use.retention_until for r in bundle_source.base.all_profiles),
        *(h.snapshot.use.retention_until for h in bundle_source.base.histories),
        *(
            r.use.profile_use.retention_until
            for r in bundle_source.base.language_profiles or ()
        ),
        *(
            r.binding.permission.retention_until
            for phase in bundle_source.commercial.phases
            for r in phase.records
            if r.snapshot is not None
        ),
        policy.gamalytic.permission.retention_until,
    ]
    return min((t for t in limits if t), default=None)


@dataclass(frozen=True, repr=False)
class ValleyReadings:
    """Original and reviewed material used for licensed rendering."""

    canonical: bytes
    editions: ReportData
    proof: ReportData
    units: ReportData
    evidence: ReportData
    retain_until: datetime | None = None


class ValleyWork(dict[str, object]):
    """Per-execution material that is never part of the HTTP status payload."""

    def __init__(self) -> None:
        super().__init__()
        self.material: ReportData = {}
        self.canonical = b""
        self.retain_until: datetime | None = None

    def readings(self, result: ReportData) -> ValleyReadings:
        return ValleyReadings(
            self.canonical,
            result["editions"],
            result["review"],
            self.material["units"],
            self.material["evidence"],
            self.retain_until,
        )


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
    scoped_material: ReportData | None = None,
) -> Flow:
    authorize()
    if scoped_material is not None and (
        not preview
        or sample
        not in (
            cohort_manifest.FACTORIO,
            cohort_manifest.OPENTTD,
            first_edition_manifest.SAMPLES[0],
        )
    ):
        raise ValueError("Different closed comparison original.")
    first_editions = sample in (
        *first_edition_manifest.SAMPLES,
        *remaining_editions.SAMPLES,
    )
    if not first_editions and sample not in (
        *cohort_manifest.SAMPLES,
        valley_review_manifest.SAMPLE,
    ):
        raise ValueError("This cohort has no registered accounting manifest.")
    factorio = sample.original == cohort_manifest.FACTORIO.original
    valley = sample.original == cohort_manifest.VALLEY.original
    now = datetime.now(tz=UTC)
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
            if factorio
            else data.report_translation.read_snapshot(
                report, language="en", shared_read=True
            )
        )
        policy = ledger.fixed_research_policy(39, POSTREVIEW_POLICY)
        grants = policy.model_plan(owner, now).source_grants
        if sample == valley_review_manifest.SAMPLE or (first_editions and valley):
            require_metric_use(policy, now)
    raw = snapshot.validate().report_json_bytes
    if sha256(raw).hexdigest() != sample.original:
        raise ValueError("Saved comparison input differs.")
    original = JointReportExport.model_validate_json(raw)
    presentation = None
    if not factorio:
        expected = saved_manifest.ENGLISH if valley else openttd_manifest.ENGLISH
        if english is None or sha256(english.payload).hexdigest() != expected:
            raise ValueError("Saved English edition differs.")
        presentation = english.validate(raw).presentation

    if valley:
        reading_deadline = deadline
        if first_editions:
            from .valley_reading import ValleyReader

            def window() -> datetime:
                authorize()
                return deadline

            reading_deadline, checked, _, _ = ValleyReader.licensed_sources(
                study, owner, report, window
            )
            if checked != raw or reading_deadline <= now:
                raise ValueError(
                    "Saved sources are no longer available in this window."
                )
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
        if isinstance(editions, ValleyWork):
            retention = reading_retention(original, view.saved, policy)
            editions.retain_until = min(reading_deadline, retention or reading_deadline)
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
        if len(allowed) != (38 if factorio else 26) or any(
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
            factorio=factorio,
        )
    answers = [
        study.receipt_answer(node, row, deadline, lookup, authorize)
        for node, row in zip(sample.shared, prior.parents, strict=True)
    ]
    authorize()
    material = scoped_material
    if first_editions and isinstance(editions, ValleyWork) and not valley:
        scoped_material = editions.material
    if scoped_material is not None:
        original_uses = original.descriptor.scope.use_versions
        keys = {(u.stream, u.version) for u in original_uses}
        scoped_material["retain_until"] = min(
            [deadline]
            + [
                g.expires_at
                for g in grants
                if (g.stream, g.original_use_version) in keys
            ]
            + [
                u.retention_until
                for u in original_uses
                if u.retention_until is not None
            ]
        )
    if isinstance(editions, ValleyWork):
        if not first_editions and sample != valley_review_manifest.SAMPLE:
            raise ValueError("Different edition replay.")
        if first_editions and not valley:
            editions.retain_until = editions.material["retain_until"]
        editions.canonical = raw
        material = editions.material
    # SC97 keeps its original request hashes and reader credits.
    return cohort_trial.run(
        sample,
        previous,
        answers,
        original,
        editions,
        replay_sc97=sample in cohort_manifest.SAMPLES,
        source_material=material,
    )
