"""Bind native report, language receipts and optional strategy to one comparison."""

from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from typing import cast
from uuid import UUID

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import blind_manifest as batch
from game_market_intel.research_reports.quality_pair import (
    blind_trial,
    coverage_manifest,
)
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_review_manifest import (
    OWNER_SHA256,
    POSTREVIEW_POLICY,
)
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
)
from game_market_intel.research_reports.strategy_inputs import (
    StrategyRequest,
    StrategySelection,
    build_bundle,
)
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.research_reports.translation_attempt import TranslationAttempt
from game_market_intel.storage.report_extension_snapshot import (
    StoredTranslationSnapshot,
)

from .cohort_study import ValleyWork
from .owned_report_translation import TranslationUnitOfWork
from .owned_strategy import OwnedStrategyService, StrategyUnitOfWork
from .paired_report_study import Flow, PairedReportStudy, ReportData


def _versions(
    spec: batch.Original,
    owner: UUID,
    raw: bytes,
    now: datetime,
    captured: dict[
        ReportLanguage, tuple[StoredTranslationSnapshot, TranslationAttempt]
    ],
) -> tuple[dict[ReportLanguage, JointReportPresentation], ReportData]:
    if set(captured) != set(LOCALE):
        raise ValueError("Missing language receipt.")
    versions = {}
    seals: ReportData = {}
    seen: set[UUID] = set()
    for lang, expected in zip(LOCALE, spec.translations, strict=True):
        snap, receipt = captured[lang]
        if (
            snap.owner != owner
            or snap.report_id != spec.report
            or snap.language != lang
            or receipt.progress != "completed"
            or receipt.settled_usd_nano is None
            or receipt.updated_at > now
            or receipt.attempt_id != snap.attempt_id
            or snap.attempt_id in seen
            or receipt.artifact_sha256 != expected
            or sha256(snap.payload).hexdigest() != expected
        ):
            raise ValueError("Different native language receipt.")
        saved = snap.validate(raw)
        if (
            saved.binding != receipt.binding
            or saved.presentation.language != lang
            or saved.presentation.untranslated_unit_ids
        ):
            raise ValueError("Different or incomplete native edition.")
        versions[lang] = saved.presentation
        seals[lang] = [str(snap.attempt_id), expected]
        seen.add(snap.attempt_id)
    return versions, seals


def resume(
    study: PairedReportStudy,
    owner: UUID,
    deadline: datetime,
    authorize: Callable[[], None],
    editions: ReportData,
    ordinal: int,
    *,
    before_delivery: bool = False,
) -> Flow:
    authorize()
    if ordinal in coverage_manifest.PREVIEWS or ordinal in coverage_manifest.BY_ORDINAL:
        if before_delivery:
            raise ValueError("This study needs its own receipts.")
        preview = ordinal in coverage_manifest.PREVIEWS
        spec: batch.Original = (
            coverage_manifest.PREVIEWS if preview else coverage_manifest.BY_ORDINAL
        )[ordinal]
    else:
        preview = ordinal in batch.PREVIEWS
        if before_delivery and not preview:
            raise ValueError("A closed batch cannot dispatch new language reviews.")
        spec = (batch.PREVIEWS if preview else batch.BY_ORDINAL)[ordinal]
    if (
        sha256(str(owner).encode()).hexdigest() != OWNER_SHA256
        or datetime.now(UTC) >= deadline
    ):
        raise ValueError("Unavailable study owner or deadline.")
    captured = {}
    with study.factory(owner) as tx:
        ledger = tx.paired_followup
        if not preview:
            history = ledger.history(study.node_for(ordinal))
            if (
                history.owner != owner
                or history.report_id != spec.report
                or history.stopped
                or history.deadline != deadline
            ):
                raise ValueError("Closed or mismatched trial.")
        policy = ledger.fixed_research_policy(39, POSTREVIEW_POLICY)
        data = cast(TranslationUnitOfWork, tx)
        snapshot = data.automatic_reports.read_active_snapshot(
            spec.report, shared_read=True
        )
        for lang in LOCALE:
            snap = data.report_translation.read_snapshot(
                spec.report, language=lang, shared_read=True
            )
            if snap is None:
                raise ValueError("Missing saved edition.")
            result = data.report_translation.command(
                spec.report, snap.attempt_id, "inspect", language=lang
            )
            if result is None:
                raise ValueError("Missing saved language attempt.")
            captured[lang] = (snap, result.receipt)
        data.rollback()

    raw = snapshot.validate().report_json_bytes
    if sha256(raw).hexdigest() != spec.original:
        raise ValueError("Saved comparison original differs.")
    original = JointReportExport.model_validate_json(raw)
    if {
        b.provider_id
        for b in original.descriptor.scope.bindings
        if b.stream in ("steam_store", "steam_reviews")
    } != {str(spec.app)}:
        raise ValueError("Different Steam application.")
    now = datetime.now(UTC)
    versions, seals = _versions(spec, owner, raw, now, captured)
    grants = tuple(policy.model_plan(owner, now).source_grants)
    uses = original.descriptor.scope.use_versions
    keys = {(u.stream, u.version) for u in uses}
    limits = [
        deadline,
        *(g.expires_at for g in grants if (g.stream, g.original_use_version) in keys),
        *(u.retention_until for u in uses if u.retention_until is not None),
    ]
    if any(not (u.storage and u.display and u.export) for u in uses):
        raise ValueError("An original source cannot be presented.")
    req = StrategyRequest(
        purpose="Paired first-edition comparison from the same saved report",
        platform="Windows",
        region="US",
        as_of=original.report.generated_at,
        selections=(
            StrategySelection(
                report_id=spec.report,
                original_sha256=spec.original,
                role="target",
                selection_reason=(
                    "Same saved game and source evidence for both workflows"
                ),
            ),
        ),
    )
    scope = build_bundle(req, {spec.report: raw}, grants, now=now)
    artifact = None
    if spec.analysis:
        authorize()
        view = OwnedStrategyService(
            cast(Callable[[UUID], StrategyUnitOfWork], study.factory)
        ).read(owner, spec.report)
        record = view.saved_receipt
        if (
            view.original != raw
            or not isinstance(view.saved, SavedSemanticResearch)
            or record is None
            or record.owner_user_id != owner
            or record.report_id != spec.report
            or record.state != "completed"
            or record.artifact_sha256 != spec.analysis
            or not record.slot_released
            or canonical_sha256(
                dict(
                    original=spec.original,
                    strategy=spec.analysis,
                    run=str(record.run_id),
                    translations=seals,
                )
            )
            != spec.analysis_seal
        ):
            raise ValueError("Different saved strategy or receipt lineage.")
        view.saved.require_readable(now)
        artifact = view.saved.artifact
        if not isinstance(artifact.bundle, NewsStrategyBundle):
            raise ValueError("Expected the retained event record.")
        limits.extend(
            r.use.retention_until
            for r in artifact.bundle.records
            if r.use.retention_until is not None
        )
    authorize()
    if datetime.now(UTC) >= min(limits):
        raise ValueError("Trial input expired.")
    material: ReportData = {}
    if isinstance(editions, ValleyWork):
        editions.canonical = raw
        editions.retain_until = min(limits)
        material = editions.material
    return blind_trial.run(
        spec,
        original,
        scope,
        versions,
        now,
        editions,
        material,
        artifact,
        before_delivery=before_delivery,
    )
