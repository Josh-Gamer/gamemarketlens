"""Expiry outcomes preserve journals and evidence; they grant no execution rights."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.gamalytic_presentation import (
    CommercialChannel,
    present_gamalytic_phase,
)

if TYPE_CHECKING:
    from test_gamalytic_phase_binding import Kind
    from test_gamalytic_presentation import saved
    from test_gamalytic_semantic_material import material
else:
    from tests.unit.test_gamalytic_phase_binding import Kind
    from tests.unit.test_gamalytic_presentation import saved
    from tests.unit.test_gamalytic_semantic_material import material


def expired(
    original: GamalyticPhaseResult,
    records: tuple[GamalyticCollectionRecord, ...],
) -> GamalyticPhaseResult:
    # A fixture of an independently published expiry, not a database sealer.
    return GamalyticPhaseResult(
        version="gamalytic-phase-result-v3",
        binding=original.binding,
        records=records,
        completed_at=original.binding.preview.phase.deadline_at + timedelta(seconds=2),
    )


def unknown(record: GamalyticCollectionRecord) -> GamalyticCollectionRecord:
    quota = record.allowance.model_dump()
    assert record.allowance.dispatched_at is not None
    stamp = record.allowance.dispatched_at
    quota.update(state="dispatched", revision=2, updated_at=stamp, closed_at=None)
    return GamalyticCollectionRecord.model_validate(
        {
            "binding": record.binding.model_dump(),
            "revision": 2,
            "receipt": {
                "binding_sha256": record.binding.sha256,
                "state": "dispatched",
                "updated_at": stamp,
            },
            "allowance": quota,
            "snapshot": None,
        }
    )


@pytest.mark.parametrize("kind", ["target", "comparisons"])
@pytest.mark.parametrize("channel", ["model", "web", "pdf"])
def test_expired_unstarted_calls_are_gaps_not_identity_evidence(
    kind: Kind, channel: CommercialChannel
) -> None:
    original = saved(kind)
    value = expired(original, ())
    before = value.model_dump_json()
    result = material(value, channel)
    assert not result.evidence and not result.catalog.facts
    assert len(result.presentation.subjects) == len(value.binding.calls)
    for subject in result.presentation.subjects:
        assert subject.state == "not_collected"
        assert subject.reason == "source_phase_expired"
        assert subject.source is None and subject.description is None
        assert not subject.metrics
    assert value.binding == original.binding
    assert value.completed_at > value.binding.preview.phase.deadline_at
    assert GamalyticPhaseResult.model_validate_json(before).model_dump_json() == before
    assert set(value.model_dump()) == {"version", "binding", "records", "completed_at"}
    assert "spent_usd_nano" not in result.presentation.model_dump_json()


@pytest.mark.parametrize("channel", ["model", "web", "pdf"])
def test_expiry_preserves_valid_evidence_unknown_usage_and_omission_separately(
    channel: CommercialChannel,
) -> None:
    original = saved("comparisons")
    first, second, _ = original.records
    pending = unknown(second)
    value = expired(original, (first, pending))
    before = value.model_dump_json()
    result = material(value, channel)
    rows = result.presentation.subjects
    assert [row.state for row in rows] == [
        "available",
        "not_collected",
        "not_collected",
    ]
    assert [row.reason for row in rows] == [
        None,
        "collection_result_unknown",
        "source_phase_expired",
    ]
    assert {row.subject_id for row in result.evidence} == {
        first.binding.request.subject_id
    }
    assert len(result.catalog.facts) == 4
    assert value.snapshots == (first.snapshot,)
    assert value.records[1] == pending
    assert pending.receipt.spent_usd_nano is None
    assert pending.receipt.dispatched_request_units == 1
    assert pending.receipt.unavailable_request_units == 1
    assert pending.allowance.state == "dispatched"
    assert value.binding.calls == original.binding.calls
    assert value.model_dump_json() == before


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_late_seal_preserves_already_valid_records_without_inventing_a_gap(
    kind: Kind,
) -> None:
    original = saved(kind)
    value = expired(original, original.records)
    assert value.records == original.records and value.snapshots == original.snapshots
    result = material(value)
    assert all(row.state == "available" for row in result.presentation.subjects)
    assert len(result.catalog.facts) == 4 * len(original.records)
    assert value.completed_at != original.completed_at
    # No complete-success or accounting mutation is part of this read model.
    assert "complete_success" not in value.model_dump()


@pytest.mark.parametrize(
    "problem",
    [
        "early",
        "duplicate",
        "reordered",
        "foreign",
        "different-binding",
        "reserved",
        "returned",
        "future-journal",
        "old-version-with-gap",
        "old-version-late",
    ],
)
def test_expiry_cannot_weaken_inventory_clocks_or_unfinished_journal_checks(
    problem: str,
) -> None:
    original = saved("comparisons")
    value = expired(original, original.records)
    changed = value.model_dump()
    records = changed["records"]
    if problem == "early":
        changed["completed_at"] = value.binding.preview.phase.deadline_at - timedelta(
            microseconds=1
        )
    elif problem == "duplicate":
        changed["records"] = (records[0], records[0])
    elif problem == "reordered":
        changed["records"] = tuple(reversed(records))
    elif problem == "foreign":
        changed["records"] = saved("target").model_dump()["records"]
    elif problem == "different-binding":
        records[0]["binding"]["request_sha256"] = "f" * 64
    elif problem in {"reserved", "returned"}:
        source = original.records[0]
        if problem == "reserved":
            quota = source.allowance.model_validate(
                {
                    **source.allowance.model_dump(),
                    "state": "reserved",
                    "revision": 1,
                    "updated_at": source.allowance.created_at,
                    "dispatched_at": None,
                    "closed_at": None,
                }
            )
            unfinished = GamalyticCollectionRecord.start(source.binding, quota)
        else:
            unfinished = GamalyticCollectionRecord.model_validate(
                {
                    **source.model_dump(),
                    "revision": 3,
                    "receipt": {
                        **source.receipt.model_dump(),
                        "state": "returned",
                        "updated_at": source.allowance.updated_at,
                        "spent_usd_nano": None,
                        "outcome": None,
                    },
                    "snapshot": None,
                }
            )
        changed["records"] = (unfinished.model_dump(), *records[1:])
    elif problem == "future-journal":
        records[0]["receipt"]["updated_at"] = value.completed_at + timedelta(seconds=1)
    elif problem == "old-version-with-gap":
        changed.update(
            version="gamalytic-phase-result-v1",
            records=(),
            completed_at=original.completed_at,
        )
    else:
        changed["version"] = "gamalytic-phase-result-v1"
    with pytest.raises(ValueError):
        GamalyticPhaseResult.model_validate(changed)


@pytest.mark.parametrize("channel", ["model", "web", "pdf"])
def test_expiry_read_still_enforces_owner_access_and_no_future_result(
    channel: CommercialChannel,
) -> None:
    value = expired(saved(), ())
    for owner, stamp in (
        (UUID(int=9000), value.completed_at),
        (value.binding.owner_user_id, value.completed_at - timedelta(microseconds=1)),
    ):
        with pytest.raises(ValueError):
            present_gamalytic_phase(
                value,
                owner_user_id=owner,
                channel=channel,
                now=stamp,
                check=lambda: None,
            )

    def revoked() -> None:
        raise PermissionError("Synthetic access was revoked")

    with pytest.raises(PermissionError):
        present_gamalytic_phase(
            value,
            owner_user_id=value.binding.owner_user_id,
            channel=channel,
            now=value.completed_at,
            check=revoked,
        )


def test_expiry_cannot_extend_model_or_retention_permission() -> None:
    original = saved()
    deadline = original.binding.preview.phase.deadline_at
    no_model = saved(permission={"expires_at": deadline})
    with pytest.raises(ValueError):
        material(expired(no_model, no_model.records), "model")
    retained = saved(
        permission={
            "expires_at": deadline,
            "retention_until": deadline + timedelta(seconds=1),
        }
    )
    value = expired(retained, retained.records)
    for channel in ("web", "pdf"):
        result = material(value, channel)
        assert not result.evidence and not result.catalog.facts
        assert result.presentation.subjects[0].state == "withheld"
        assert result.presentation.subjects[0].reason == "retention_expired"


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_legacy_result_bytes_and_deadline_validation_remain_unchanged(
    kind: Kind,
) -> None:
    original = saved(kind)
    encoded = original.model_dump_json()
    reopened = GamalyticPhaseResult.model_validate_json(encoded)
    assert reopened.version == "gamalytic-phase-result-v1"
    assert reopened.model_dump_json() == encoded and reopened.sha256 == original.sha256
    with pytest.raises(ValueError):
        GamalyticPhaseResult.model_validate(
            {
                **original.model_dump(),
                "completed_at": original.binding.preview.phase.deadline_at,
            }
        )
