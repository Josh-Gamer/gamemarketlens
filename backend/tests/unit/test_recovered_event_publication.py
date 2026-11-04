"""Recovered C content, readback and absence; synthetic model/SQL snapshots only."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.research_reports.event_absence import (
    EventAbsenceEvidence,
    SavedEventAbsence,
)
from game_market_intel.research_reports.saved_events import SavedEventOutcome
from game_market_intel.services.event_publication import prepare_event_publication
from game_market_intel.storage.postgresql.news_outcome import RawEventPublicationCapture

if TYPE_CHECKING:
    from test_recovered_event_input import fixture
    from test_saved_events import publication_fixture
else:
    from tests.unit.test_recovered_event_input import fixture
    from tests.unit.test_saved_events import publication_fixture


@pytest.mark.parametrize("rejected", [False, True])
def test_recovered_result_saves_reopens_and_preserves_fee_and_owner(
    tmp_path: Path, rejected: bool
) -> None:
    f = fixture()
    calls = len(f.source.calls)
    sample = publication_fixture(
        f.source,
        f.rebuild(),
        rejected=rejected,
        before=f.captured,
        worker=f.worker,
        accounting_wait=f.waiting,
    )
    evidence = sample.evidence
    seal = sample.value.validate_creation(evidence)
    target = tmp_path / "synthetic-event.json"
    target.write_bytes(sample.value.to_bytes())
    loaded = SavedEventOutcome.model_validate_json(target.read_bytes())
    assert loaded == sample.value
    assert (
        sample.read(now=f.source.execution.deadline_at + timedelta(seconds=1))
        == sample.value
    )
    assert all(
        row.money is None and row.budget_assessment is not None for row in loaded.web
    )
    assert (
        evidence.before.attempt.source_charges
        == evidence.completion.attempt.source_charges
    )
    assert evidence.completion.attempt.result is None
    assert not evidence.completion.attempt.successful_report
    assert len(f.source.calls) == calls
    with pytest.raises(ValueError):
        sample.value.validate_creation(replace(evidence, accounting_wait=None))
    with pytest.raises(ValueError):
        loaded.validate_read(
            evidence.before.original_bytes,
            context=replace(sample.value.context, owner_user_id=UUID(int=9901)),
            seal=seal,
            attempt=evidence.completion.attempt,
            model_completion=evidence.completion.complete(sample.value.artifact),
            now=loaded.completed_at,
        )
    captured = RawEventPublicationCapture(
        json.dumps(
            dict(
                collection=evidence.journal.model_dump(mode="json"),
                web=[row.model_dump(mode="json") for row in evidence.web],
                attempt=evidence.completion.attempt.model_dump(mode="json"),
                completion=evidence.completion.model_dump(mode="json"),
                captured_at=sample.value.completed_at.isoformat(),
            )
        ).encode(),
        evidence.journal,
        evidence.projections,
        True,
    ).validate()
    snapshot = prepare_event_publication(
        f.captured,
        captured,
        sample.value.artifact,
        policy=evidence.policy,
        quote=evidence.quote,
        checkpoint=evidence.checkpoint,
        worker=f.worker,
        accounting_wait=f.waiting,
    )
    assert snapshot.payload == sample.value.to_bytes()
    assert (
        snapshot.validate(f.captured.original_bytes, now=loaded.completed_at) == loaded
    )


def test_recovered_no_evidence_publishes_absence_without_models_or_full_success() -> (
    None
):
    f = fixture(source_failed=True, usable=False)
    value = f.rebuild()
    assert value.records == ()
    with pytest.raises(ValueError, match="absent"):
        value.model_binding(UUID(int=9902), now=f.source.now())
    evidence = EventAbsenceEvidence(
        before=f.captured,
        policy=f.source.execution.policy,
        quote=f.source.quote,
        checkpoint=f.source.checkpoint,
        worker=f.worker,
        journal=value.journal,
        projections=value.projections,
        web=value.web,
        attempt=f.captured.attempt,
        accounting_wait=f.waiting,
    )
    saved = SavedEventAbsence.capture(evidence, now=f.source.now())
    assert saved.kind == "no_evidence"
    raw = RawEventPublicationCapture(
        json.dumps(
            dict(
                collection=value.journal.model_dump(mode="json"),
                web=[row.model_dump(mode="json") for row in value.web],
                attempt=evidence.attempt.model_dump(mode="json"),
                completion=None,
                captured_at=f.source.now().isoformat(),
            )
        ).encode(),
        value.journal,
        value.projections,
        False,
    ).validate()
    snapshot = prepare_event_publication(
        f.captured,
        raw,
        None,
        policy=evidence.policy,
        quote=evidence.quote,
        checkpoint=evidence.checkpoint,
        worker=f.worker,
        accounting_wait=f.waiting,
    )
    assert snapshot.model_completion is None
    assert not snapshot.attempt.successful_report and snapshot.attempt.result is None
    assert snapshot.attempt.original == f.captured.attempt.original
    assert snapshot.attempt.source_charges == f.captured.attempt.source_charges
    assert len(f.source.calls) == 1
    assert (
        snapshot.validate(
            f.captured.original_bytes, now=f.source.now() + timedelta(days=2)
        )
        == saved
    )
    with pytest.raises(ValueError):
        SavedEventAbsence.capture(
            replace(evidence, accounting_wait=None), now=f.source.now()
        )
