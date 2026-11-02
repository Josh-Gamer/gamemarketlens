"""Synthetic readback of atomic collection/quota acknowledgements; no I/O."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.gamalytic_allowance import (
    GamalyticAllowanceReservation,
)
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticCollectionBinding,
)
from game_market_intel.research_reports.gamalytic_collection_receipt import (
    GamalyticAllowanceOutcome,
    GamalyticCollectionReceipt,
    GamalyticProjectionOutcome,
    GamalyticTransportOutcome,
)
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
)
from game_market_intel.sources.gamalytic_detail import GamalyticDetailSnapshot

if TYPE_CHECKING:
    from test_gamalytic_collection_receipt import DEADLINE, DONE, NOW, binding, snapshot
else:
    from tests.unit.test_gamalytic_collection_receipt import (
        DEADLINE,
        DONE,
        NOW,
        binding,
        snapshot,
    )

DISPATCHED = NOW + timedelta(seconds=1)
PROJECTED = DONE + timedelta(seconds=1)
PUBLISHED = DONE + timedelta(seconds=2)


def allowance(
    value: GamalyticCollectionBinding,
    state: str = "reserved",
    *,
    finished_at: datetime = DONE,
) -> GamalyticAllowanceReservation:
    """Stored quota facts, independently supplied from the collection receipt."""
    revision = {
        "reserved": 1,
        "denied": 1,
        "dispatched": 2,
        "released": 2,
        "finished": 3,
    }[state]
    sent = state in {"dispatched", "finished"}
    terminal = state in {"denied", "released", "finished"}
    updated = (
        finished_at
        if state in {"finished", "released"}
        else DISPATCHED
        if state == "dispatched"
        else NOW
    )
    return GamalyticAllowanceReservation.model_validate(
        {
            "operation_id": value.operation_id,
            "owner_user_id": value.owner_user_id,
            "attempt_id": value.attempt_id,
            "binding_sha256": value.sha256,
            "allowance_sha256": value.supplier_allowance_sha256,
            "state": state,
            "revision": revision,
            "created_at": NOW,
            "updated_at": updated,
            "dispatched_at": DISPATCHED if sent else None,
            "closed_at": updated if terminal else None,
        }
    )


def initial(value: GamalyticCollectionBinding) -> GamalyticCollectionReceipt:
    return GamalyticCollectionReceipt(
        binding_sha256=value.sha256, state="reserved", updated_at=NOW
    )


def returned(
    value: GamalyticCollectionBinding,
    *,
    size: int = 10,
    status: int = 200,
    now: datetime = DONE,
) -> GamalyticCollectionReceipt:
    return (
        initial(value)
        .dispatch(value, DISPATCHED)
        .observe(
            CollectionObservation(
                status_code=status,
                received_bytes=size,
                body_complete=True,
                elapsed_ms=20,
            ),
            now,
        )
    )


def projected(
    value: GamalyticCollectionBinding | None = None,
) -> GamalyticCollectionRecord:
    value = binding() if value is None else value
    saved = snapshot(
        value,
        ',"description":"A synthetic overview","copiesSold":0,"players":1,'
        '"owners":2,"avgPlaytime":3,"revenue":4,"totalRevenue":5',
    )
    # The real transport projects after awaiting response accounting.
    saved = GamalyticDetailSnapshot.model_validate(
        {**saved.model_dump(), "retrieved_at": PROJECTED}
    )
    receipt = returned(value, size=saved.response_bytes).project(
        value, saved, PUBLISHED
    )
    return GamalyticCollectionRecord(
        binding=value,
        revision=4,
        receipt=receipt,
        allowance=allowance(value, "finished"),
        snapshot=saved,
    )


def test_reserved_readback_keeps_request_binding_and_unknown_occupancy() -> None:
    value = binding()
    record = GamalyticCollectionRecord.start(value, allowance(value))
    restored = GamalyticCollectionRecord.model_validate_json(record.model_dump_json())
    assert restored == record
    assert restored.binding.context == value.context
    assert restored.allowance.operation_id == value.operation_id
    assert restored.receipt.state == "reserved"
    assert restored.allowance.occupies(NOW + timedelta(days=30))
    assert restored.receipt.spent_usd_nano is None
    assert restored.snapshot is None
    assert "occupies" not in restored.allowance.model_dump()
    assert "unavailable_request_units" not in restored.receipt.model_dump()


def test_denial_is_a_saved_omission_without_dispatch_or_spend() -> None:
    value = binding()
    record = GamalyticCollectionRecord.start(value, allowance(value, "denied"))
    restored = GamalyticCollectionRecord.model_validate_json(record.model_dump_json())
    assert restored.revision == 1
    assert restored.receipt.state == "released"
    assert isinstance(restored.receipt.outcome, GamalyticAllowanceOutcome)
    assert restored.receipt.outcome.reason == "supplier_allowance_exhausted"
    assert restored.allowance.state == "denied"
    assert not restored.allowance.occupies(NOW + timedelta(days=30))
    assert restored.receipt.dispatched_request_units == 0
    assert restored.receipt.spent_usd_nano is None
    with pytest.raises(ValueError):
        restored.receipt.dispatch(value, DISPATCHED)


def test_dispatched_unknown_stays_occupied_and_is_not_released_on_readback() -> None:
    value = binding()
    record = GamalyticCollectionRecord(
        binding=value,
        revision=2,
        receipt=initial(value).dispatch(value, DISPATCHED),
        allowance=allowance(value, "dispatched"),
        snapshot=None,
    )
    restored = GamalyticCollectionRecord.model_validate_json(record.model_dump_json())
    assert restored.allowance.occupies(NOW + timedelta(days=30))
    assert restored.receipt.observation is None
    assert restored.receipt.outcome is None
    assert restored.receipt.spent_usd_nano is None
    with pytest.raises(ValueError):
        restored.receipt.release(value, "source_wait_expired", DONE)


@pytest.mark.parametrize("status", [200, 401, 503])
def test_observed_response_finishes_quota_before_content_or_failure_publication(
    status: int,
) -> None:
    value = binding()
    record = GamalyticCollectionRecord(
        binding=value,
        revision=3,
        receipt=returned(value, status=status),
        allowance=allowance(value, "finished"),
        snapshot=None,
    )
    restored = GamalyticCollectionRecord.model_validate_json(record.model_dump_json())
    assert restored.receipt.state == "returned"
    assert restored.allowance.state == "finished"
    assert restored.allowance.closed_at == restored.receipt.updated_at == DONE
    assert restored.allowance.occupies(DONE + timedelta(hours=23))
    assert not restored.allowance.occupies(DONE + timedelta(days=1))
    assert restored.receipt.spent_usd_nano is None
    assert restored.receipt.outcome is None


def test_projection_after_response_preserves_exact_content_and_purpose_counts() -> None:
    record = projected()
    restored = GamalyticCollectionRecord.model_validate_json(record.model_dump_json())
    assert restored == record
    assert restored.snapshot is not None
    assert restored.allowance.closed_at == DONE < restored.snapshot.retrieved_at
    assert restored.snapshot.retrieved_at < restored.receipt.updated_at == PUBLISHED
    assert isinstance(restored.receipt.outcome, GamalyticProjectionOutcome)
    assert restored.receipt.outcome.model_text_available
    assert restored.receipt.outcome.model_metric_count == 4
    assert restored.receipt.spent_usd_nano == 0
    assert restored.allowance.occupies(PUBLISHED)


def test_stored_content_without_model_permission_is_not_promoted_on_readback() -> None:
    value = binding()
    permission = CollectionPermission.model_validate(
        {**value.permission.model_dump(), "model_text": False, "model_metrics": False}
    )
    record = projected(binding(permission=permission))
    restored = GamalyticCollectionRecord.model_validate_json(record.model_dump_json())
    assert restored.snapshot is not None and restored.snapshot.description is not None
    assert isinstance(restored.receipt.outcome, GamalyticProjectionOutcome)
    assert not restored.receipt.outcome.model_text_available
    assert restored.receipt.outcome.model_metric_count == 0


def test_late_failure_preserves_known_response_without_refunding_usage() -> None:
    value = binding()
    later = DEADLINE + timedelta(seconds=1)
    record = GamalyticCollectionRecord(
        binding=value,
        revision=4,
        receipt=returned(value, status=503).fail(value, "gamalytic_upstream", later),
        allowance=allowance(value, "finished"),
        snapshot=None,
    )
    restored = GamalyticCollectionRecord.model_validate_json(record.model_dump_json())
    assert restored.receipt.outcome is not None
    assert restored.receipt.outcome.kind == "ordinary_failure"
    assert restored.allowance.closed_at == DONE
    assert restored.allowance.occupies(later)
    assert restored.receipt.dispatched_request_units == 1
    assert restored.receipt.spent_usd_nano == 0


def test_late_transport_closure_retains_unknown_provider_acceptance() -> None:
    value = binding()
    later = DEADLINE + timedelta(seconds=1)
    record = GamalyticCollectionRecord(
        binding=value,
        revision=3,
        receipt=initial(value)
        .dispatch(value, DISPATCHED)
        .transport_failed(value, "gamalytic_timeout", later),
        allowance=allowance(value, "finished", finished_at=later),
        snapshot=None,
    )
    restored = GamalyticCollectionRecord.model_validate_json(record.model_dump_json())
    assert isinstance(restored.receipt.outcome, GamalyticTransportOutcome)
    assert restored.receipt.outcome.provider_acceptance == "unknown"
    assert restored.receipt.observation is None
    assert restored.allowance.closed_at == restored.receipt.updated_at == later
    assert restored.allowance.occupies(later)


def test_undispatched_release_is_atomic_and_never_claims_zero_spend() -> None:
    value = binding()
    record = GamalyticCollectionRecord(
        binding=value,
        revision=2,
        receipt=initial(value).release(value, "source_wait_expired", DONE),
        allowance=allowance(value, "released"),
        snapshot=None,
    )
    restored = GamalyticCollectionRecord.model_validate_json(record.model_dump_json())
    assert not restored.allowance.occupies(DONE)
    assert restored.allowance.dispatched_at is None
    assert restored.receipt.spent_usd_nano is None
    assert restored.receipt.dispatched_request_units == 0


@pytest.mark.parametrize("state", ["dispatched", "finished", "released"])
def test_existing_calls_cannot_be_restarted_as_new_registration(state: str) -> None:
    value = binding()
    prior = allowance(value, state)
    before = prior.model_dump_json()
    with pytest.raises(ValueError, match="cannot be registered again"):
        GamalyticCollectionRecord.start(value, prior)
    assert prior.model_dump_json() == before


@pytest.mark.parametrize(
    "field,replacement",
    [
        ("owner_user_id", UUID(int=91)),
        ("attempt_id", UUID(int=92)),
        ("operation_id", UUID(int=93)),
        ("binding_sha256", "f" * 64),
        ("allowance_sha256", "f" * 64),
    ],
)
def test_foreign_allowance_cannot_acknowledge_owned_collection(
    field: str,
    replacement: Any,
) -> None:
    data = projected().model_dump()
    data["allowance"][field] = replacement
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord.model_validate(data)


@pytest.mark.parametrize(
    "field,replacement",
    [
        ("owner_user_id", UUID(int=91)),
        ("attempt_id", UUID(int=92)),
        ("operation_id", UUID(int=93)),
        ("request_sha256", "f" * 64),
        ("parent_execution_sha256", "f" * 64),
        ("policy_sha256", "f" * 64),
        ("identity_sha256", "f" * 64),
        ("supplier_allowance_sha256", "f" * 64),
        ("request", {"subject_id": "other-subject", "steam_app_id": 12345}),
    ],
)
def test_changed_binding_cannot_reuse_original_receipt_and_quota(
    field: str,
    replacement: Any,
) -> None:
    data = projected().model_dump()
    data["binding"][field] = replacement
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord.model_validate(data)


@pytest.mark.parametrize(
    "field", ["binding", "revision", "receipt", "allowance", "snapshot"]
)
def test_required_readback_fields_are_not_defaulted(field: str) -> None:
    data = projected().model_dump()
    del data[field]
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord.model_validate(data)


@pytest.mark.parametrize(
    "section,field",
    [
        ("receipt", "binding_sha256"),
        ("receipt", "state"),
        ("receipt", "updated_at"),
        ("allowance", "state"),
        ("allowance", "revision"),
        ("allowance", "dispatched_at"),
        ("allowance", "closed_at"),
    ],
)
def test_missing_nested_accounting_is_not_inferred(section: str, field: str) -> None:
    data = projected().model_dump()
    del data[section][field]
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord.model_validate(data)


@pytest.mark.parametrize("state", ["reserved", "dispatched", "released", "denied"])
def test_a_returned_response_requires_finished_allowance(state: str) -> None:
    value = binding()
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord(
            binding=value,
            revision=3,
            receipt=returned(value),
            allowance=allowance(value, state),
            snapshot=None,
        )


@pytest.mark.parametrize("revision", [0, 1, 2, 3, 5, True, "4"])
def test_projection_revision_cannot_hide_missing_transitions(revision: Any) -> None:
    data = projected().model_dump()
    data["revision"] = revision
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord.model_validate(data)


@pytest.mark.parametrize("updated", [DONE - timedelta(microseconds=1), DEADLINE])
def test_publication_cannot_precede_observation_or_outlive_execution(
    updated: datetime,
) -> None:
    data = projected().model_dump()
    data["receipt"]["updated_at"] = updated
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord.model_validate(data)


@pytest.mark.parametrize("created", [NOW - timedelta(microseconds=1), DEADLINE])
def test_reservation_must_have_been_created_within_original_execution(
    created: datetime,
) -> None:
    value = binding()
    data = GamalyticCollectionRecord.start(value, allowance(value)).model_dump()
    data["allowance"].update(created_at=created, updated_at=created)
    data["receipt"]["updated_at"] = created
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord.model_validate(data)


def test_dispatch_at_deadline_is_not_an_acknowledged_current_call() -> None:
    value = binding()
    data = GamalyticCollectionRecord.start(value, allowance(value)).model_dump()
    data["revision"] = 2
    data["receipt"].update(state="dispatched", updated_at=DEADLINE)
    data["allowance"].update(
        state="dispatched", revision=2, updated_at=DEADLINE, dispatched_at=DEADLINE
    )
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord.model_validate(data)


def test_observed_response_and_quota_finish_require_same_acknowledged_time() -> None:
    value = binding()
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord(
            binding=value,
            revision=3,
            receipt=returned(value, now=PROJECTED),
            allowance=allowance(value, "finished"),
            snapshot=None,
        )


@pytest.mark.parametrize(
    "field,replacement",
    [
        ("name", "Changed retained name"),
        ("description", "Changed retained description"),
        ("response_sha256", "f" * 64),
        ("response_bytes", 1),
        ("request", {"subject_id": "other-subject", "steam_app_id": 12345}),
    ],
)
def test_changed_snapshot_cannot_reuse_saved_projection_receipt(
    field: str,
    replacement: Any,
) -> None:
    data = projected().model_dump()
    data["snapshot"][field] = replacement
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord.model_validate(data)


@pytest.mark.parametrize(
    "field,replacement",
    [
        ("snapshot_sha256", "f" * 64),
        ("model_metric_count", 3),
        ("model_text_available", False),
    ],
)
def test_projection_hash_and_qualified_counts_are_recomputed(
    field: str,
    replacement: Any,
) -> None:
    data = projected().model_dump()
    data["receipt"]["outcome"][field] = replacement
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord.model_validate(data)


@pytest.mark.parametrize("purpose", ["model_text", "model_metrics"])
def test_rebound_permission_cannot_preserve_unpermitted_model_evidence(
    purpose: str,
) -> None:
    data = projected().model_dump()
    data["binding"]["permission"][purpose] = False
    rebound = GamalyticCollectionBinding.model_validate(data["binding"])
    data["receipt"]["binding_sha256"] = rebound.sha256
    data["allowance"]["binding_sha256"] = rebound.sha256
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord.model_validate(data)


@pytest.mark.parametrize("retrieved", [NOW, PUBLISHED + timedelta(microseconds=1)])
def test_rehashed_projection_time_still_must_follow_dispatch_and_precede_publish(
    retrieved: datetime,
) -> None:
    data = projected().model_dump()
    data["snapshot"]["retrieved_at"] = retrieved
    saved = GamalyticDetailSnapshot.model_validate(data["snapshot"])
    data["receipt"]["outcome"]["snapshot_sha256"] = fingerprint(
        saved.model_dump(mode="json")
    )
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord.model_validate(data)


def test_projection_outcome_cannot_survive_missing_snapshot() -> None:
    data = projected().model_dump()
    data["snapshot"] = None
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord.model_validate(data)


def test_returned_only_receipt_cannot_smuggle_unpublished_snapshot() -> None:
    value = binding()
    saved = snapshot(value)
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord(
            binding=value,
            revision=3,
            receipt=returned(value, size=saved.response_bytes),
            allowance=allowance(value, "finished"),
            snapshot=saved,
        )
