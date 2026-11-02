"""Mixed runtime publication: real typed graphs, synthetic source/model custody.

Mock transactions test acknowledgement and isolation, not native SQL admission.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.event_absence import EventAbsenceEvidence
from game_market_intel.research_reports.news_review import NewsEventArtifact
from game_market_intel.research_reports.saved_events import EventSaveEvidence
from game_market_intel.services.event_publication import (
    DurableEventPublication,
    prepare_event_publication,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.storage.postgresql.news_outcome import RawEventPublicationCapture

if TYPE_CHECKING:
    from test_event_absence import fixture as absent
    from test_saved_events import fixture as reviewed
else:
    from tests.unit.test_event_absence import fixture as absent
    from tests.unit.test_saved_events import fixture as reviewed


def case(
    mode: str,
) -> tuple[
    Any,
    EventSaveEvidence | EventAbsenceEvidence,
    RawEventPublicationCapture,
    NewsEventArtifact | None,
]:
    evidence: EventSaveEvidence | EventAbsenceEvidence
    if mode == "absence":
        probe, evidence = absent("extract_failed")
        completion = None
        attempt = evidence.attempt
        stamp = probe.now()
        artifact = None
    else:
        sample = reviewed(
            source="mixed" if mode in {"gap", "rejected"} else mode,
            rejected=mode == "rejected",
            web_failure=("extract", "upstream") if mode == "gap" else None,
        )
        probe, evidence = sample.probe, sample.evidence
        completion = sample.evidence.completion
        attempt, stamp = completion.attempt, completion.captured_at
        artifact = sample.value.artifact
    raw = dict(
        collection=evidence.journal.model_dump(mode="json"),
        web=[row.model_dump(mode="json") for row in evidence.web],
        attempt=attempt.model_dump(mode="json"),
        completion=completion.model_dump(mode="json") if completion else None,
        captured_at=stamp.isoformat(),
    )
    return (
        probe,
        evidence,
        RawEventPublicationCapture(
            json.dumps(raw).encode(),
            evidence.journal,
            evidence.projections,
            artifact is not None,
        ),
        artifact,
    )


@pytest.mark.parametrize(
    "mode", ["mixed", "web", "steam", "gap", "rejected", "absence"]
)
def test_prepare_preserves_valid_evidence_gaps_and_actual_accounting(mode: str) -> None:
    _, evidence, raw, artifact = case(mode)
    original = evidence.before.attempt.model_dump_json()
    captured = raw.validate()
    snapshot = prepare_event_publication(
        evidence.before,
        captured,
        artifact,
        policy=evidence.policy,
        quote=evidence.quote,
        checkpoint=evidence.checkpoint,
        worker=evidence.worker,
    )
    saved = snapshot.validate(
        evidence.before.original_bytes,
        now=snapshot.attempt.expires_at + timedelta(seconds=1),
    )
    assert saved.collection == evidence.journal
    assert len(saved.web) == len(evidence.web)
    assert (
        snapshot.model_completion is None
        if artifact is None
        else snapshot.model_completion is not None
    )
    if artifact is not None:
        assert saved.kind == "reviewed" and saved.artifact == artifact
    else:
        assert saved.kind == "no_evidence" and snapshot.attempt.news_absence is not None
    assert not snapshot.attempt.successful_report and snapshot.attempt.result is None
    assert evidence.before.attempt.model_dump_json() == original
    assert snapshot.attempt.source_charges == captured.ledger.attempt.source_charges


@pytest.mark.parametrize(
    "change",
    ["missing", "owner", "request", "clock", "naive", "reviewed", "web_inventory"],
)
def test_detached_recapture_rejects_missing_or_inconsistent_records(
    change: str,
) -> None:
    _, _, captured, _ = case("mixed")
    raw = json.loads(captured.payload)
    if change == "missing":
        raw.pop("attempt")
    elif change == "owner":
        raw["attempt"]["owner_user_id"] = str(UUID(int=900))
    elif change == "request":
        raw["attempt"]["request_sha256"] = "0" * 64
    elif change == "clock":
        raw["captured_at"] = (
            captured.validate().ledger.captured_at + timedelta(seconds=1)
        ).isoformat()
    elif change == "naive":
        raw["captured_at"] = "2026-01-01T00:00:00"
    elif change == "reviewed":
        raw["completion"] = None
    else:
        raw["web"] *= 2
    with pytest.raises((ValueError, ResearchCostUnavailable)):
        replace(captured, payload=json.dumps(raw).encode()).validate()


@pytest.mark.parametrize("mode", ["mixed", "absence"])
@pytest.mark.parametrize("paused", [False, True])
@pytest.mark.parametrize(
    "fault", ["none", "commit", "exit", "readback", "request", "digest"]
)
def test_atomic_receipt_and_unknown_commit_never_repeat_publication(
    mode: str,
    paused: bool,
    fault: str,
) -> None:
    probe, evidence, detached, artifact = case(mode)
    snapshot = prepare_event_publication(
        evidence.before,
        detached.validate(),
        artifact,
        policy=evidence.policy,
        quote=evidence.quote,
        checkpoint=evidence.checkpoint,
        worker=evidence.worker,
    )
    prior = evidence.checkpoint
    assert prior.current is not None
    stamp = detached.validate().ledger.captured_at
    data = prior.model_dump()
    data["completed"] += (
        {
            **prior.current.model_dump(),
            "completed_at": stamp,
            "reference": dict(
                kind="news_absence" if artifact is None else "news",
                report_id=snapshot.report_id,
                content_sha256=snapshot.seal.outcome_sha256,
                operation_id=evidence.journal.run_id,
            ),
        },
    )
    next_phase = prior.inventory.phases[len(data["completed"])]
    data["current"] = (
        None
        if paused
        else dict(
            phase=next_phase.phase,
            started_at=stamp,
            deadline_at=stamp + timedelta(seconds=next_phase.seconds),
        )
    )
    if fault == "request":
        data["request_sha256"] = "0" * 64
    if fault == "digest":
        data["completed"][-1]["reference"]["content_sha256"] = "0" * 64
    after = ProductJobCheckpoint.model_validate(data)
    work = MagicMock()
    work.__enter__.return_value = work
    work.news_outcomes.publish_events.return_value = after
    work.news_outcomes.read_events.return_value = (
        replace(snapshot, payload=snapshot.payload + b" ")
        if fault == "readback"
        else snapshot
    )
    if fault == "commit":
        work.commit.side_effect = RuntimeError("Synthetic acknowledgement loss")
    if fault == "exit":
        work.__exit__.side_effect = RuntimeError("Synthetic exit loss")
    with probe.scope():
        service = DurableEventPublication(
            lambda _owner: work,
            InlineResearchReportExecutor(),
            evidence.worker.product,
            check=lambda: None,
        )

        def publish() -> Any:
            return service._publish_events(
                evidence.journal,
                snapshot,
                evidence.before,
                evidence.quote,
                prior,
            )

        if fault in {"commit", "exit"}:
            with pytest.raises(ResearchCostUncertain):
                publish()
            with pytest.raises(ResearchCostUncertain):
                publish()
            work.commit.assert_called_once()
        elif fault != "none":
            with pytest.raises((ValueError, ResearchCostUnavailable)):
                publish()
            work.commit.assert_not_called()
        else:
            result = publish()
            assert result.snapshot == snapshot
            assert result.progress.checkpoint == after
            assert result.progress.awaiting_authentication == paused
            assert bool(result.progress.released_worker) == paused
            work.commit.assert_called_once()
            with pytest.raises(ResearchCostUnavailable):
                publish()
    work.news_outcomes.publish_events.assert_called_once()
    work.news_outcomes.read_events.assert_called_once()


def test_web_graph_validation_occurs_after_capture_transaction_exits() -> None:
    probe, evidence, detached, _ = case("mixed")
    active = False
    work = MagicMock()

    def enter() -> Any:
        nonlocal active
        active = True
        return work

    def leave(*_: Any) -> bool:
        nonlocal active
        active = False
        return False

    work.__enter__.side_effect, work.__exit__.side_effect = enter, leave
    raw = MagicMock()

    def validate() -> Any:
        assert not active
        return detached.validate()

    raw.validate.side_effect = validate
    work.news_outcomes.capture_events.return_value = raw
    with probe.scope():
        service = DurableEventPublication(
            lambda _owner: work,
            InlineResearchReportExecutor(),
            evidence.worker.product,
            check=lambda: None,
        )
        result = service._capture_events(evidence.journal, reviewed=True)
    assert result.collection == evidence.journal
    raw.validate.assert_called_once()
    work.commit.assert_not_called()
