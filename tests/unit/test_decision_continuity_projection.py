"""Decision-context private projection contract tests."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from game_market_intel.config import load_settings
from game_market_intel.examples import (
    get_example_pack_by_cli_id,
    run_example_pack_analysis,
)
from game_market_intel.models import AnalysisExport
from game_market_intel.services.decision_continuity import (
    DecisionContinuityBundle,
    DecisionContinuityCaptureRequest,
    DecisionTriageItemRequest,
    build_decision_continuity_bundle,
)
from game_market_intel.storage import (
    CustomInputReviewMetadata,
    SafeAnalysisTrace,
    SourceLabelCoverage,
    StorageValidationError,
    decision_id_for_snapshot,
    snapshot_id_for_run,
)


def _export() -> AnalysisExport:
    result = run_example_pack_analysis(
        get_example_pack_by_cli_id("hades"),
        settings=load_settings(env_file=None),
    )
    return AnalysisExport.model_validate(json.loads(result.json_export))


def _review(export: AnalysisExport) -> CustomInputReviewMetadata:
    return CustomInputReviewMetadata(
        competitor_input_kind="CSV",
        feedback_input_kind="TXT",
        competitor_record_count=len(export.normalized_inputs.competitors),
        feedback_record_count=len(export.normalized_inputs.player_feedback),
        required_competitor_columns_present=("name", "genre", "platforms"),
        required_competitor_columns_missing=(),
        competitor_source_type_status="not_supplied",
        competitor_source_label_coverage=SourceLabelCoverage(
            present_count=len(export.normalized_inputs.competitors),
            total_count=len(export.normalized_inputs.competitors),
        ),
        feedback_source_metadata_columns_present=(),
        feedback_source_metadata_status="not_applicable_for_txt",
        feedback_source_label_coverage=SourceLabelCoverage(
            present_count=len(export.normalized_inputs.player_feedback),
            total_count=len(export.normalized_inputs.player_feedback),
        ),
        supplied_project_context_fields=("Target market",),
        missing_project_context_fields=(),
    )


def _build(
    export: AnalysisExport,
    *triage: DecisionTriageItemRequest,
    title: str | None = None,
    review: CustomInputReviewMetadata | None = None,
    trace: SafeAnalysisTrace | None = None,
) -> DecisionContinuityBundle:
    game = export.normalized_inputs.game
    return build_decision_continuity_bundle(
        project_id="project-alpha",
        run_id="run-alpha",
        captured_at=datetime(2026, 7, 23, 12, tzinfo=UTC),
        title=title or game.name,
        context_target_market=game.target_market,
        context_platforms=game.platforms,
        context_genre=game.genre,
        context_audience=game.audience,
        context_business_question=game.business_question,
        input_review_metadata=review or _review(export),
        provider_mode=export.provider_metadata.mode,
        public_json_schema_version=export.schema_version,
        safe_analysis_trace=trace
        or SafeAnalysisTrace.model_validate(export.analysis_trace.model_dump()),
        capture=DecisionContinuityCaptureRequest(
            json_export=export,
            triage_items=triage,
        ),
    )


def test_projection_is_bounded_ordered_and_deduplicates_referenced_evidence() -> None:
    export = _export()
    bundle = _build(
        export,
        DecisionTriageItemRequest(
            item_key="recommendation:0",
            disposition="hold",
            note="  commercial judgment\n",
        ),
        DecisionTriageItemRequest(
            item_key="opportunity:0",
            disposition="advance",
            note="",
        ),
        DecisionTriageItemRequest(
            item_key="risk:0",
            disposition="no_current_follow_up",
            note=" ",
        ),
    )

    snapshot = bundle.snapshot
    assert snapshot.snapshot_id == snapshot_id_for_run("run-alpha")
    assert bundle.decision.decision_id == decision_id_for_snapshot(snapshot.snapshot_id)
    assert snapshot.item_keys == (
        "opportunity:0",
        "risk:0",
        "recommendation:0",
    )
    assert tuple(item.item_key for item in bundle.decision.items) == snapshot.item_keys
    assert bundle.decision.items[1].note == " "
    assert snapshot.recommendations[0].derived_from == (
        export.recommendation_candidates[0].derived_from
    )

    expected_ids: list[str] = []
    for finding in (*snapshot.opportunities, *snapshot.risks):
        expected_ids.extend(finding.evidence_ids)
    for recommendation in snapshot.recommendations:
        expected_ids.extend(recommendation.supporting_evidence_ids)
    projected_ids = [item.evidence_id for item in snapshot.competitor_evidence]
    projected_ids.extend(item.evidence_id for item in snapshot.feedback_evidence)
    assert set(projected_ids) == set(expected_ids)
    assert len(projected_ids) == len(set(projected_ids))

    payload = snapshot.model_dump(mode="json")
    assert set(payload) == {
        "snapshot_version",
        "snapshot_id",
        "project_id",
        "run_id",
        "projection_kind",
        "captured_at",
        "analysis_generated_at",
        "source_public_json_schema_version",
        "safe_analysis_trace",
        "scope_summary",
        "opportunities",
        "risks",
        "recommendations",
        "competitor_evidence",
        "feedback_evidence",
    }
    serialized = json.dumps(payload)
    for excluded in (
        "executive_snapshot",
        "competitor_summary",
        "player_feedback_themes",
        "evidence_audit",
        "source_register",
        "markdown",
        "normalized_inputs",
    ):
        assert f'"{excluded}":' not in serialized
    assert len(snapshot.opportunities) == 1
    assert len(snapshot.risks) == 1
    assert len(snapshot.recommendations) == 1


@pytest.mark.parametrize("mismatch", ["title", "count", "trace"])
def test_projection_rejects_metadata_export_mismatch(mismatch: str) -> None:
    export = _export()
    title: str | None = None
    review: CustomInputReviewMetadata | None = None
    trace: SafeAnalysisTrace | None = None
    if mismatch == "title":
        title = "Different title"
    elif mismatch == "count":
        review = _review(export).model_copy(update={"competitor_record_count": 99})
    else:
        trace = SafeAnalysisTrace.model_validate(
            export.analysis_trace.model_dump() | {"model": "different-model"}
        )

    with pytest.raises(StorageValidationError):
        _build(
            export,
            DecisionTriageItemRequest(
                item_key="opportunity:0",
                disposition="not_assessed",
                note="",
            ),
            title=title,
            review=review,
            trace=trace,
        )


def test_projection_rejects_missing_duplicate_and_malformed_references() -> None:
    export = _export()
    opportunity = export.opportunities_and_risks[0]
    missing_reference_export = export.model_copy(
        update={
            "opportunities_and_risks": (
                opportunity.model_copy(update={"evidence_ids": ("fb-aaaaaaaaaaaa",)}),
                *export.opportunities_and_risks[1:],
            )
        }
    )
    with pytest.raises(StorageValidationError):
        _build(
            missing_reference_export,
            DecisionTriageItemRequest(
                item_key="opportunity:0",
                disposition="advance",
                note="",
            ),
        )

    malformed_reference_export = export.model_copy(
        update={
            "opportunities_and_risks": (
                opportunity.model_copy(update={"evidence_ids": ("wrong-family",)}),
                *export.opportunities_and_risks[1:],
            )
        }
    )
    with pytest.raises(StorageValidationError):
        _build(
            malformed_reference_export,
            DecisionTriageItemRequest(
                item_key="opportunity:0",
                disposition="advance",
                note="",
            ),
        )

    wrong_family_id = "fb-bbbbbbbbbbbb"
    wrong_family_export = export.model_copy(
        update={
            "normalized_inputs": export.normalized_inputs.model_copy(
                update={
                    "competitors": (
                        export.normalized_inputs.competitors[0].model_copy(
                            update={"evidence_id": wrong_family_id}
                        ),
                        *export.normalized_inputs.competitors[1:],
                    )
                }
            ),
            "opportunities_and_risks": (
                opportunity.model_copy(update={"evidence_ids": (wrong_family_id,)}),
                *export.opportunities_and_risks[1:],
            ),
        }
    )
    with pytest.raises(StorageValidationError):
        _build(
            wrong_family_export,
            DecisionTriageItemRequest(
                item_key="opportunity:0",
                disposition="advance",
                note="",
            ),
        )

    competitors = export.normalized_inputs.competitors
    duplicate_export = export.model_copy(
        update={
            "normalized_inputs": export.normalized_inputs.model_copy(
                update={
                    "competitors": (
                        competitors[0],
                        competitors[1].model_copy(
                            update={"evidence_id": competitors[0].evidence_id}
                        ),
                    )
                }
            )
        }
    )
    with pytest.raises(StorageValidationError):
        _build(
            duplicate_export,
            DecisionTriageItemRequest(
                item_key="opportunity:0",
                disposition="advance",
                note="",
            ),
        )


def test_projection_rejects_unknown_duplicate_or_zero_triage_items() -> None:
    export = _export()
    valid = DecisionTriageItemRequest(
        item_key="opportunity:0",
        disposition="advance",
        note="",
    )
    for triage in (
        (),
        (valid, valid),
        (
            DecisionTriageItemRequest(
                item_key="recommendation:99",
                disposition="hold",
                note="",
            ),
        ),
    ):
        with pytest.raises(StorageValidationError):
            _build(export, *triage)
