"""Mixed owned snapshots preserve valid results without new source or model work."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import DailyUsage
from game_market_intel.research_reports.event_absence import SavedEventAbsence
from game_market_intel.research_reports.saved_events import (
    MAX_SAVED_EVENTS_BYTES,
    SavedEventOutcome,
)
from game_market_intel.storage.event_snapshot import StoredEventSnapshot

if TYPE_CHECKING:
    from test_event_absence import fixture as absent
    from test_saved_events import fixture as reviewed
    from test_saved_news import fixture as legacy
else:
    from tests.unit.test_event_absence import fixture as absent
    from tests.unit.test_saved_events import fixture as reviewed
    from tests.unit.test_saved_news import fixture as legacy


def capture(
    mode: str = "mixed", *, finite: bool = False
) -> tuple[bytes, SavedEventOutcome | SavedEventAbsence, StoredEventSnapshot]:
    if mode == "absence":
        p, e = absent("extract_failed")
        value = SavedEventAbsence.capture(e, now=p.now())
        return (
            e.before.original_bytes,
            value,
            StoredEventSnapshot.capture(
                value.to_bytes(),
                owner=value.context.owner_user_id,
                report_id=value.proof.original.report_id,
                context=value.context,
                seal=value.validate_creation(e),
                attempt=e.attempt.accept_news_absence(value.proof),
                model_completion=None,
            ),
        )
    case = reviewed(
        source="mixed" if mode in {"gap", "rejected"} else mode,
        finite=finite,
        rejected=mode == "rejected",
        web_failure=("extract", "upstream") if mode == "gap" else None,
    )
    saved, evidence = case.value, case.evidence
    return (
        evidence.before.original_bytes,
        saved,
        StoredEventSnapshot.capture(
            saved.to_bytes(),
            owner=saved.context.owner_user_id,
            report_id=saved.original.report_id,
            context=saved.context,
            seal=saved.validate_creation(evidence),
            attempt=evidence.completion.attempt,
            model_completion=evidence.completion.complete(saved.artifact),
        ),
    )


@pytest.mark.parametrize(
    "mode", ["mixed", "web", "steam", "gap", "rejected", "absence"]
)
def test_saved_read_survives_execution_expiry_with_original_gaps_and_accounting(
    mode: str,
) -> None:
    canonical, value, snapshot = capture(mode)
    before = snapshot.attempt.model_dump_json()
    read = snapshot.validate(
        canonical, now=snapshot.attempt.expires_at + timedelta(seconds=1)
    )
    assert read == value
    assert snapshot.attempt.model_dump_json() == before
    usage = DailyUsage.from_attempts(
        snapshot.owner, snapshot.attempt.window, (snapshot.attempt,)
    )
    assert usage.paid_attempts == 1 and usage.successful_reports == 0
    assert not hasattr(snapshot, "projections")
    assert read.web == value.web  # Source money and failed-page metadata remain exact.
    if mode == "gap":
        assert isinstance(read, SavedEventOutcome)
        assert read.web[-1].failure is not None and read.artifact.records
    if mode == "rejected":
        assert isinstance(read, SavedEventOutcome)
        assert read.artifact.review.decisions[0].status == "reject"


@pytest.mark.parametrize("mode", ["mixed", "absence"])
@pytest.mark.parametrize("change", ["owner", "report", "request", "bytes", "seal"])
def test_owned_capture_cannot_be_bypassed_by_dataclass_construction(
    mode: str, change: str
) -> None:
    canonical, value, snapshot = capture(mode)
    if change == "owner":
        altered = replace(snapshot, owner=UUID(int=900))
    elif change == "report":
        altered = replace(snapshot, report_id="report-000000000099")
    elif change == "request":
        altered = replace(
            snapshot, context=replace(snapshot.context, request_sha256="1" * 64)
        )
    elif change == "bytes":
        altered = replace(snapshot, payload=snapshot.payload + b" ")
    else:
        altered = replace(
            snapshot, seal=snapshot.seal.model_copy(update={"outcome_sha256": "1" * 64})
        )
    with pytest.raises(ValueError, match="lookup key"):
        altered.validate(canonical, now=value.completed_at)


def test_original_and_model_completion_are_required_independent_records() -> None:
    canonical, value, snapshot = capture()
    with pytest.raises(ValueError, match="lookup key"):
        replace(snapshot, model_completion=None).validate(
            canonical, now=value.completed_at
        )
    with pytest.raises(ValueError, match="captured seal"):
        snapshot.validate(canonical + b" ", now=value.completed_at)
    completion = snapshot.model_completion
    assert completion is not None
    with pytest.raises(ValueError, match="captured seal"):
        replace(
            snapshot,
            model_completion=completion.model_copy(
                update={"artifact_sha256": "1" * 64}
            ),
        ).validate(canonical, now=value.completed_at)
    original, gap, absence = capture("absence")
    with pytest.raises(ValueError, match="lookup key"):
        replace(absence, model_completion=completion).validate(
            original, now=gap.completed_at
        )


def test_absence_requires_the_original_unused_model_disposition() -> None:
    original, value, snapshot = capture("absence")
    p, e = absent("extract_failed")
    assert p is not None
    with pytest.raises(ValueError, match="original and ledger"):
        replace(snapshot, attempt=e.attempt).validate(original, now=value.completed_at)


def test_external_retention_still_limits_the_retained_evidence() -> None:
    original, value, snapshot = capture("web", finite=True)
    assert snapshot.validate(original, now=value.completed_at) == value
    with pytest.raises(ValueError, match="retention"):
        snapshot.validate(original, now=value.completed_at + timedelta(days=365))


@pytest.mark.parametrize("mode", ["mixed", "absence"])
def test_legacy_or_oversized_data_does_not_enter_the_new_decoder(mode: str) -> None:
    original, value, snapshot = capture(mode)
    for payload in (
        b"",
        b" " * (MAX_SAVED_EVENTS_BYTES + 1),
        b"[]",
        legacy().value.to_bytes(),
    ):
        with pytest.raises(ValueError):
            replace(snapshot, payload=payload).validate(
                original, now=value.completed_at
            )
