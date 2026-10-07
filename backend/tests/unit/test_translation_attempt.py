"""Translation recovery keeps uncertainty distinct from known billed failures."""

from __future__ import annotations

from datetime import timedelta
from itertools import product
from uuid import UUID

import pytest

from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.research_reports.translation_attempt import (
    TranslationAttempt,
    TranslationProgress,
)
from tools.verification.publication_fixtures import NOW


def reserved() -> TranslationAttempt:
    return TranslationAttempt(
        attempt_id=UUID(int=2),
        binding=TranslationBinding(
            owner_user_id=UUID(int=1),
            report_id="report-123456789abc",
            canonical_sha256="a" * 64,
            language="zh-CN",
            sources_sha256="b" * 64,
        ),
        created_at=NOW,
        updated_at=NOW,
    )


def receipts() -> dict[TranslationProgress, TranslationAttempt]:
    first = reserved()
    dispatched = first.advance("dispatched", now=NOW + timedelta(seconds=1))
    settled = dispatched.advance(
        "settled", now=NOW + timedelta(seconds=2), settled_usd_nano=123
    )
    return {
        "reserved": first,
        "dispatched": dispatched,
        "settled": settled,
        "completed": settled.advance(
            "completed", now=NOW + timedelta(seconds=3), artifact_sha256="c" * 64
        ),
        "failed_before_dispatch": first.advance(
            "failed_before_dispatch", now=NOW + timedelta(seconds=1)
        ),
        "failed_after_settlement": settled.advance(
            "failed_after_settlement", now=NOW + timedelta(seconds=3)
        ),
        "uncertain": dispatched.advance("uncertain", now=NOW + timedelta(seconds=2)),
    }


@pytest.mark.parametrize("progress", list(receipts()))
def test_only_terminal_known_failures_allow_a_new_explicit_attempt(
    progress: TranslationProgress,
) -> None:
    value = receipts()[progress]
    assert value.allows_explicit_retry == (
        progress in {"failed_before_dispatch", "failed_after_settlement"}
    )


@pytest.mark.parametrize(
    ("current", "target"),
    list(
        product(
            (
                "completed",
                "failed_before_dispatch",
                "failed_after_settlement",
                "uncertain",
            ),
            receipts(),
        )
    ),
)
def test_no_terminal_receipt_can_be_reopened_or_overwritten(
    current: TranslationProgress, target: TranslationProgress
) -> None:
    value = receipts()[current]
    before = value.model_dump_json()
    with pytest.raises(ValueError, match="transition"):
        value.advance(target, now=NOW + timedelta(seconds=5))
    assert value.model_dump_json() == before


@pytest.mark.parametrize("progress", ["dispatched", "settled"])
def test_interruption_preserves_exact_known_usage_without_retry(
    progress: TranslationProgress,
) -> None:
    value = receipts()[progress]
    unknown = value.advance("uncertain", now=NOW + timedelta(seconds=5))
    assert unknown.settled_usd_nano == value.settled_usd_nano
    assert unknown.dispatched_at == value.dispatched_at
    assert unknown.binding == value.binding and unknown.attempt_id == value.attempt_id
    assert not unknown.allows_explicit_retry
    assert TranslationAttempt.model_validate_json(unknown.model_dump_json()) == unknown


@pytest.mark.parametrize("progress", list(receipts()))
def test_storage_proof_allows_only_a_new_attempt_without_changing_old_unknown(
    progress: TranslationProgress,
) -> None:
    value = receipts()[progress]
    document = dict(value.model_dump(), replacement_allowed=True)
    if progress != "uncertain":
        with pytest.raises(ValueError, match="Replacement proof"):
            TranslationAttempt.model_validate(document)
        return
    projected = TranslationAttempt.model_validate(document)
    assert projected.allows_explicit_retry
    assert projected.settled_usd_nano is None
    assert projected.attempt_id == value.attempt_id
    with pytest.raises(ValueError, match="transition"):
        projected.advance("completed", now=NOW + timedelta(seconds=10))


def test_empty_eligible_content_can_finish_with_zero_calls_and_zero_cost() -> None:
    done = reserved().advance(
        "completed", now=NOW, settled_usd_nano=0, artifact_sha256="c" * 64
    )
    assert done.dispatched_at is None and done.settled_usd_nano == 0
    assert not done.allows_explicit_retry


@pytest.mark.parametrize(
    "fault", ["backwards", "naive", "no_cost", "no_artifact", "usage"]
)
def test_invalid_receipts_cannot_invent_completion_or_settlement(fault: str) -> None:
    value = receipts()["settled"]
    with pytest.raises(ValueError):
        if fault == "backwards":
            value.advance("completed", now=NOW, artifact_sha256="c" * 64)
        elif fault == "naive":
            value.advance("completed", now=NOW.replace(tzinfo=None))
        elif fault == "no_cost":
            reserved().advance("completed", now=NOW, artifact_sha256="c" * 64)
        elif fault == "no_artifact":
            value.advance("completed", now=NOW + timedelta(seconds=5))
        else:
            value.advance(
                "uncertain",
                now=NOW + timedelta(seconds=5),
                settled_usd_nano=0,
            )
