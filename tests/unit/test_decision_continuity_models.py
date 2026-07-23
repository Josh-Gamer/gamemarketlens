"""Private decision-continuity model contract tests."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from game_market_intel.storage import (
    DecisionItem,
    DecisionRecord,
    DecisionScopeSummary,
    ResultSnapshot,
    SafeAnalysisTrace,
    SnapshotCompetitorEvidence,
    SnapshotFeedbackEvidence,
    SnapshotFinding,
    decision_id_for_snapshot,
    snapshot_id_for_run,
    utf16_code_unit_length,
    validate_snapshot_decision_relationship,
)

CMP_ID = "cmp-111111111111"
FB_ID = "fb-222222222222"


def _trace() -> SafeAnalysisTrace:
    return SafeAnalysisTrace(
        generated_at=datetime(2026, 7, 23, 10, tzinfo=UTC),
        provider="mock",
        model="deterministic-mock-v1",
        prompt_version="mock-competitor-summary-v1",
        feedback_analyzer_version="deterministic-keyword-rules-v1",
        opportunity_risk_analyzer_version="deterministic-opportunity-risk-rules-v1",
        recommendation_candidate_analyzer_version=(
            "deterministic-recommendation-candidate-rules-v1"
        ),
        executive_snapshot_analyzer_version="deterministic-executive-snapshot-v1",
    )


def _snapshot(*, run_id: str = "run-alpha", title: str = "Duplicate") -> ResultSnapshot:
    snapshot_id = snapshot_id_for_run(run_id)
    return ResultSnapshot(
        snapshot_id=snapshot_id,
        project_id="project-alpha",
        run_id=run_id,
        captured_at=datetime(2026, 7, 23, 11, tzinfo=UTC),
        analysis_generated_at=_trace().generated_at,
        source_public_json_schema_version="3c.3",
        safe_analysis_trace=_trace(),
        scope_summary=DecisionScopeSummary(
            project_name="Project Alpha",
            target_market="North America",
            platforms=("PC",),
            genre="Action",
            audience="Core players",
            business_question="What should be reviewed?",
            competitor_count=1,
            feedback_count=1,
            game_source_label="Supplied brief",
        ),
        opportunities=(
            SnapshotFinding(
                item_key="opportunity:0",
                family="opportunity",
                original_index=0,
                title=title,
                analysis="Generated opportunity analysis",
                evidence_ids=(CMP_ID, FB_ID),
            ),
        ),
        risks=(
            SnapshotFinding(
                item_key="risk:0",
                family="risk",
                original_index=0,
                title=title,
                analysis="Generated risk analysis",
                evidence_ids=(FB_ID,),
            ),
        ),
        competitor_evidence=(
            SnapshotCompetitorEvidence(
                evidence_id=CMP_ID,
                name="Competitor",
                genre="Action",
                platforms=("PC",),
                positioning="Positioning",
                differentiators=("Fast combat",),
                source_label="Competitor CSV",
                source_url="https://example.invalid/competitor",
                source_type="store page",
            ),
        ),
        feedback_evidence=(
            SnapshotFeedbackEvidence(
                evidence_id=FB_ID,
                text="Feedback body",
                source_label="Feedback TXT",
            ),
        ),
    )


def _decision(snapshot: ResultSnapshot, *, note: str = "") -> DecisionRecord:
    return DecisionRecord(
        decision_id=decision_id_for_snapshot(snapshot.snapshot_id),
        snapshot_id=snapshot.snapshot_id,
        items=(
            DecisionItem(
                item_key="opportunity:0",
                disposition="not_assessed",
                note=note,
            ),
            DecisionItem(item_key="risk:0", disposition="hold", note="  keep\n "),
        ),
    )


def test_versions_discriminators_ids_timezone_and_duplicate_titles_are_strict() -> None:
    snapshot = _snapshot()
    decision = _decision(snapshot)

    assert snapshot.snapshot_version == 1
    assert snapshot.projection_kind == "decision_context_v1"
    assert decision.decision_version == 1
    assert decision.revision == 1
    assert snapshot.opportunities[0].title == snapshot.risks[0].title
    assert snapshot.opportunities[0].item_key != snapshot.risks[0].item_key
    validate_snapshot_decision_relationship(snapshot, decision)

    with pytest.raises(ValidationError):
        ResultSnapshot.model_validate(snapshot.model_dump() | {"unexpected": True})
    with pytest.raises(ValidationError):
        ResultSnapshot.model_validate(
            snapshot.model_dump() | {"captured_at": datetime(2026, 7, 23, 11)}
        )
    with pytest.raises(ValidationError):
        ResultSnapshot.model_validate(snapshot.model_dump() | {"snapshot_version": 2})
    with pytest.raises(ValidationError):
        DecisionRecord.model_validate(decision.model_dump() | {"decision_version": 2})
    with pytest.raises(ValidationError):
        ResultSnapshot.model_validate(
            snapshot.model_dump() | {"snapshot_id": "../escape"}
        )


def test_decision_items_enforce_keys_dispositions_nonempty_and_canonical_order() -> (
    None
):
    snapshot = _snapshot()
    for disposition in (
        "not_assessed",
        "advance",
        "hold",
        "no_current_follow_up",
    ):
        item = DecisionItem(
            item_key="opportunity:0",
            disposition=disposition,
            note="",
        )
        assert item.disposition == disposition

    invalid_records = (
        (),
        (
            DecisionItem(item_key="risk:0", disposition="hold"),
            DecisionItem(item_key="opportunity:0", disposition="advance"),
        ),
        (
            DecisionItem(item_key="opportunity:0", disposition="hold"),
            DecisionItem(item_key="opportunity:0", disposition="advance"),
        ),
    )
    for items in invalid_records:
        with pytest.raises(ValidationError):
            DecisionRecord(
                decision_id=decision_id_for_snapshot(snapshot.snapshot_id),
                snapshot_id=snapshot.snapshot_id,
                items=items,
            )
    with pytest.raises(ValidationError):
        DecisionItem(item_key="opportunity:01", disposition="hold")
    with pytest.raises(ValidationError):
        SnapshotFinding(
            item_key="risk:0",
            family="opportunity",
            original_index=0,
            title="Mismatch",
            analysis="Analysis",
            evidence_ids=(CMP_ID,),
        )


def test_note_length_matches_javascript_utf16_and_preserves_whitespace() -> None:
    exact_bmp = "x" * 500
    exact_astral = "😀" * 250
    assert utf16_code_unit_length(exact_bmp) == 500
    assert utf16_code_unit_length(exact_astral) == 500
    assert (
        DecisionItem(
            item_key="opportunity:0", disposition="advance", note=exact_astral
        ).note
        == exact_astral
    )
    whitespace = "  line one\nline two  "
    assert _decision(_snapshot(), note=whitespace).items[0].note == whitespace

    for over_limit in ("x" * 501, "😀" * 250 + "x"):
        with pytest.raises(ValidationError):
            DecisionItem(
                item_key="opportunity:0",
                disposition="advance",
                note=over_limit,
            )
    with pytest.raises(ValidationError):
        DecisionItem(
            item_key="opportunity:0",
            disposition="advance",
            note="\ud800",
        )


def test_snapshot_decision_relationship_and_snapshot_scoped_evidence_fail_closed() -> (
    None
):
    first = _snapshot(run_id="run-alpha")
    second = _snapshot(run_id="run-beta")
    assert (
        first.competitor_evidence[0].evidence_id
        == second.competitor_evidence[0].evidence_id
    )
    assert first.snapshot_id != second.snapshot_id

    with pytest.raises(ValueError):
        validate_snapshot_decision_relationship(first, _decision(second))
    with pytest.raises(ValidationError):
        ResultSnapshot.model_validate(
            first.model_dump()
            | {
                "competitor_evidence": (),
            }
        )
