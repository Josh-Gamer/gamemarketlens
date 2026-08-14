"""Build the private decision-context projection from a validated public export."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from pydantic import ValidationError

from game_market_intel.ingestion.loaders import (
    CustomInputError,
    normalize_custom_context,
    normalize_custom_platforms,
)
from game_market_intel.models import AnalysisExport, ProviderMode
from game_market_intel.storage.continuity_models import (
    DecisionDisposition,
    DecisionItem,
    DecisionRecord,
    DecisionScopeSummary,
    ResultSnapshot,
    SnapshotCompetitorEvidence,
    SnapshotFeedbackEvidence,
    SnapshotFinding,
    SnapshotRecommendation,
    decision_id_for_snapshot,
    snapshot_id_for_run,
    validate_snapshot_decision_relationship,
)
from game_market_intel.storage.errors import StorageValidationError
from game_market_intel.storage.models import (
    CustomInputReviewMetadata,
    SafeAnalysisTrace,
)

_ITEM_KEY_PATTERN = re.compile(r"^(opportunity|risk|recommendation):(0|[1-9][0-9]*)$")
_EVIDENCE_ID_PATTERN = re.compile(r"^(cmp|fb)-[0-9a-f]{12}$")


@dataclass(frozen=True)
class DecisionTriageItemRequest:
    item_key: str
    disposition: DecisionDisposition
    note: str


@dataclass(frozen=True)
class DecisionContinuityCaptureRequest:
    json_export: AnalysisExport
    triage_items: Sequence[DecisionTriageItemRequest]


@dataclass(frozen=True)
class DecisionContinuityBundle:
    snapshot: ResultSnapshot
    decision: DecisionRecord


def _projection_error() -> StorageValidationError:
    return StorageValidationError(
        "Decision continuity capture is inconsistent or incomplete; review the "
        "completed result and retry without changing its saved context."
    )


def _validated_trace(export: AnalysisExport) -> SafeAnalysisTrace:
    try:
        return SafeAnalysisTrace.model_validate(export.analysis_trace.model_dump())
    except (TypeError, ValueError, ValidationError) as exc:
        raise _projection_error() from exc


def _validate_metadata_match(
    *,
    export: AnalysisExport,
    title: str,
    context_target_market: str | None,
    context_platforms: Sequence[str],
    context_genre: str | None,
    context_audience: str | None,
    context_business_question: str | None,
    input_review_metadata: CustomInputReviewMetadata,
    provider_mode: ProviderMode,
    public_json_schema_version: str,
    safe_analysis_trace: SafeAnalysisTrace,
) -> None:
    game = export.normalized_inputs.game
    try:
        expected_context = (
            normalize_custom_context(
                context_target_market,
                "Target market",
                "target_market",
            ),
            normalize_custom_platforms(context_platforms),
            normalize_custom_context(context_genre, "Genre", "genre"),
            normalize_custom_context(context_audience, "Audience", "audience"),
            normalize_custom_context(
                context_business_question,
                "Business question",
                "business_question",
            ),
        )
    except (CustomInputError, TypeError, ValueError) as exc:
        raise _projection_error() from exc
    export_trace = _validated_trace(export)
    if (
        title != game.name
        or expected_context
        != (
            game.target_market,
            game.platforms,
            game.genre,
            game.audience,
            game.business_question,
        )
        or input_review_metadata.competitor_record_count
        != len(export.normalized_inputs.competitors)
        or input_review_metadata.feedback_record_count
        != len(export.normalized_inputs.player_feedback)
        or public_json_schema_version != export.schema_version
        or safe_analysis_trace != export_trace
        or export.analysis_trace.generated_at != export.generated_at
        or export.provider_metadata.provider != export.analysis_trace.provider
        or export.provider_metadata.model != export.analysis_trace.model
        or export.provider_metadata.prompt_version
        != export.analysis_trace.prompt_version
        or provider_mode != export.provider_metadata.mode
    ):
        raise _projection_error()


def _triage_by_key(
    triage_items: Sequence[DecisionTriageItemRequest],
) -> dict[str, DecisionTriageItemRequest]:
    if not triage_items:
        raise _projection_error()
    by_key: dict[str, DecisionTriageItemRequest] = {}
    for item in triage_items:
        if _ITEM_KEY_PATTERN.fullmatch(item.item_key) is None:
            raise _projection_error()
        if item.item_key in by_key:
            raise _projection_error()
        by_key[item.item_key] = item
    return by_key


def build_decision_continuity_bundle(
    *,
    project_id: str,
    run_id: str,
    captured_at: datetime,
    title: str,
    context_target_market: str | None,
    context_platforms: Sequence[str],
    context_genre: str | None,
    context_audience: str | None,
    context_business_question: str | None,
    input_review_metadata: CustomInputReviewMetadata,
    provider_mode: ProviderMode,
    public_json_schema_version: str,
    safe_analysis_trace: SafeAnalysisTrace,
    capture: DecisionContinuityCaptureRequest,
) -> DecisionContinuityBundle:
    """Project validated 3c.3 data into one immutable private continuity pair."""

    export = capture.json_export
    _validate_metadata_match(
        export=export,
        title=title,
        context_target_market=context_target_market,
        context_platforms=context_platforms,
        context_genre=context_genre,
        context_audience=context_audience,
        context_business_question=context_business_question,
        input_review_metadata=input_review_metadata,
        provider_mode=provider_mode,
        public_json_schema_version=public_json_schema_version,
        safe_analysis_trace=safe_analysis_trace,
    )
    triage_by_key = _triage_by_key(capture.triage_items)
    source_findings = {
        "opportunity": tuple(
            item
            for item in export.opportunities_and_risks
            if item.kind == "opportunity"
        ),
        "risk": tuple(
            item for item in export.opportunities_and_risks if item.kind == "risk"
        ),
    }
    available_keys = {
        f"{family}:{index}"
        for family, items in source_findings.items()
        for index, _item in enumerate(items)
    } | {
        f"recommendation:{index}"
        for index, _item in enumerate(export.recommendation_candidates)
    }
    if set(triage_by_key) - available_keys:
        raise _projection_error()

    opportunities: list[SnapshotFinding] = []
    risks: list[SnapshotFinding] = []
    recommendations: list[SnapshotRecommendation] = []
    decision_items: list[DecisionItem] = []
    referenced_evidence_ids: set[str] = set()

    for family in ("opportunity", "risk"):
        target = opportunities if family == "opportunity" else risks
        for index, item in enumerate(source_findings[family]):
            item_key = f"{family}:{index}"
            triage = triage_by_key.get(item_key)
            if triage is None:
                continue
            if any(
                _EVIDENCE_ID_PATTERN.fullmatch(evidence_id) is None
                for evidence_id in item.evidence_ids
            ):
                raise _projection_error()
            target.append(
                SnapshotFinding(
                    item_key=item_key,
                    family=family,
                    original_index=index,
                    title=item.title,
                    analysis=item.analysis,
                    evidence_ids=item.evidence_ids,
                )
            )
            decision_items.append(
                DecisionItem(
                    item_key=item_key,
                    disposition=triage.disposition,
                    note=triage.note,
                )
            )
            referenced_evidence_ids.update(item.evidence_ids)

    for index, recommendation in enumerate(export.recommendation_candidates):
        item_key = f"recommendation:{index}"
        triage = triage_by_key.get(item_key)
        if triage is None:
            continue
        if any(
            _EVIDENCE_ID_PATTERN.fullmatch(evidence_id) is None
            for evidence_id in recommendation.supporting_evidence_ids
        ):
            raise _projection_error()
        recommendations.append(
            SnapshotRecommendation(
                item_key=item_key,
                original_index=index,
                title=recommendation.title,
                recommendation_type=recommendation.recommendation_type,
                rationale=recommendation.rationale,
                caveat=recommendation.caveat,
                supporting_evidence_ids=recommendation.supporting_evidence_ids,
                derived_from=recommendation.derived_from,
            )
        )
        decision_items.append(
            DecisionItem(
                item_key=item_key,
                disposition=triage.disposition,
                note=triage.note,
            )
        )
        referenced_evidence_ids.update(recommendation.supporting_evidence_ids)

    if len(decision_items) != len(triage_by_key):
        raise _projection_error()

    competitor_ids = [item.evidence_id for item in export.normalized_inputs.competitors]
    feedback_ids = [
        item.evidence_id for item in export.normalized_inputs.player_feedback
    ]
    if any(
        re.fullmatch(r"cmp-[0-9a-f]{12}", evidence_id) is None
        for evidence_id in competitor_ids
    ) or any(
        re.fullmatch(r"fb-[0-9a-f]{12}", evidence_id) is None
        for evidence_id in feedback_ids
    ):
        raise _projection_error()
    all_source_ids = competitor_ids + feedback_ids
    if len(set(all_source_ids)) != len(all_source_ids):
        raise _projection_error()
    if referenced_evidence_ids - set(all_source_ids):
        raise _projection_error()

    competitor_evidence = tuple(
        SnapshotCompetitorEvidence(
            evidence_id=item.evidence_id,
            name=item.name,
            genre=item.genre,
            platforms=item.platforms,
            positioning=item.positioning,
            differentiators=item.differentiators,
            source_label=item.source_label,
            source_url=str(item.source_url),
            source_type=item.source_type,
        )
        for item in export.normalized_inputs.competitors
        if item.evidence_id in referenced_evidence_ids
    )
    feedback_evidence = tuple(
        SnapshotFeedbackEvidence(
            evidence_id=item.evidence_id,
            text=item.text,
            source_label=item.source_label,
            source_url=str(item.source_url) if item.source_url is not None else None,
            source_type=item.source_type,
        )
        for item in export.normalized_inputs.player_feedback
        if item.evidence_id in referenced_evidence_ids
    )
    snapshot_id = snapshot_id_for_run(run_id)
    try:
        snapshot = ResultSnapshot(
            snapshot_id=snapshot_id,
            project_id=project_id,
            run_id=run_id,
            captured_at=captured_at,
            analysis_generated_at=export.generated_at,
            source_public_json_schema_version=export.schema_version,
            safe_analysis_trace=_validated_trace(export),
            scope_summary=DecisionScopeSummary(
                project_name=export.normalized_inputs.game.name,
                target_market=export.normalized_inputs.game.target_market,
                platforms=export.normalized_inputs.game.platforms,
                genre=export.normalized_inputs.game.genre,
                audience=export.normalized_inputs.game.audience,
                business_question=export.normalized_inputs.game.business_question,
                competitor_count=len(export.normalized_inputs.competitors),
                feedback_count=len(export.normalized_inputs.player_feedback),
                game_source_label=export.normalized_inputs.game.source_label,
            ),
            opportunities=tuple(opportunities),
            risks=tuple(risks),
            recommendations=tuple(recommendations),
            competitor_evidence=competitor_evidence,
            feedback_evidence=feedback_evidence,
        )
        decision = DecisionRecord(
            decision_id=decision_id_for_snapshot(snapshot_id),
            snapshot_id=snapshot_id,
            items=tuple(decision_items),
        )
        validate_snapshot_decision_relationship(snapshot, decision)
    except (TypeError, ValueError, ValidationError) as exc:
        raise _projection_error() from exc
    return DecisionContinuityBundle(snapshot=snapshot, decision=decision)
