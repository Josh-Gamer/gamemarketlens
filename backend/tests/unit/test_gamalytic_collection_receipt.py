"""Offline execution binding, quota ownership and safe evidence receipt checks."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticCollectionBinding,
)
from game_market_intel.research_reports.gamalytic_collection_receipt import (
    GamalyticCollectionReceipt,
    GamalyticOrdinaryFailure,
    GamalyticProjectionOutcome,
    GamalyticTransportOutcome,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
)
from game_market_intel.sources.gamalytic_detail import (
    GAMALYTIC_DETAIL_BYTES,
    GamalyticDetailRequest,
    GamalyticDetailSnapshot,
    project_gamalytic_detail,
)

NOW = datetime(2026, 10, 26, tzinfo=UTC)
DONE = NOW + timedelta(seconds=3)
DEADLINE = NOW + timedelta(seconds=100)


def binding(**changes: Any) -> GamalyticCollectionBinding:
    values: dict[str, Any] = dict(
        owner_user_id=UUID(int=1),
        attempt_id=UUID(int=2),
        request_sha256="a" * 64,
        parent_execution_sha256="b" * 64,
        policy_sha256="c" * 64,
        operation_id=UUID(int=3),
        identity_sha256="d" * 64,
        request=GamalyticDetailRequest(subject_id="subject-0", steam_app_id=12345),
        permission=CollectionPermission(
            authorization_reference="synthetic-commercial-permission",
            expires_at=DEADLINE,
            retention_until=None,
            model_text=True,
            model_metrics=True,
            display=True,
            export=True,
            synthetic=True,
        ),
        supplier_allowance_sha256="e" * 64,
        source_charge="explicitly-included-no-incremental-charge",
        created_at=NOW,
        deadline_at=DEADLINE,
    )
    return GamalyticCollectionBinding.model_validate({**values, **changes})


def session() -> BusinessSessionAuthorization:
    return BusinessSessionAuthorization(
        owner=UUID(int=1),
        session=UUID(int=4),
        credential_digest=b"x" * 32,
        deadline=DEADLINE,
        idle_deadline=DEADLINE,
    )


def current(value: GamalyticCollectionBinding, **changes: Any) -> None:
    kwargs: dict[str, Any] = dict(
        parent_execution_sha256=value.parent_execution_sha256,
        policy_sha256=value.policy_sha256,
        identity_sha256=value.identity_sha256,
        supplier_allowance_sha256=value.supplier_allowance_sha256,
        permission=value.permission,
        authorization=session(),
        now=NOW,
    )
    context = changes.pop("context", value.context)
    value.require_current(context, **{**kwargs, **changes})


def receipt(value: GamalyticCollectionBinding) -> GamalyticCollectionReceipt:
    return GamalyticCollectionReceipt(
        binding_sha256=value.sha256, state="reserved", updated_at=NOW
    )


def observed(
    value: GamalyticCollectionBinding,
    *,
    status: int = 200,
    size: int = 10,
    complete: bool = True,
) -> GamalyticCollectionReceipt:
    return (
        receipt(value)
        .dispatch(value, NOW)
        .observe(
            CollectionObservation(
                status_code=status,
                received_bytes=size,
                body_complete=complete,
                elapsed_ms=20,
            ),
            DONE,
        )
    )


def snapshot(
    value: GamalyticCollectionBinding, content: str = ""
) -> GamalyticDetailSnapshot:
    body = (
        '{"steamId":"12345","itemType":"game","name":"Fixture game"' + content + "}"
    ).encode()
    return project_gamalytic_detail(body, value.request, DONE)


def test_current_binding_roundtrip_keeps_original_request_and_no_credentials() -> None:
    value = binding()
    current(value)
    restored = GamalyticCollectionBinding.model_validate_json(value.model_dump_json())
    assert restored == value
    assert restored.sha256 == value.sha256
    assert restored.context == ProductExecutionContext(
        UUID(int=1), UUID(int=2), "a" * 64
    )
    assert "credential_digest" not in value.model_dump()
    assert "sha256" not in value.model_dump()


@pytest.mark.parametrize(
    "field,value",
    [
        ("owner_user_id", UUID(int=0)),
        ("attempt_id", UUID(int=0)),
        ("operation_id", UUID(int=0)),
        ("request_sha256", "missing"),
        ("supplier_allowance_sha256", ""),
        ("created_at", DEADLINE),
        ("deadline_at", NOW),
        ("deadline_at", DEADLINE + timedelta(seconds=1)),
        ("created_at", NOW.replace(tzinfo=None)),
        ("source_charge", "assumed-free"),
    ],
)
def test_invalid_binding_is_not_an_execution_grant(field: str, value: Any) -> None:
    with pytest.raises((ValueError, ResearchCostUnavailable)):
        binding(**{field: value})


@pytest.mark.parametrize(
    "field",
    [
        "parent_execution_sha256",
        "policy_sha256",
        "identity_sha256",
        "supplier_allowance_sha256",
    ],
)
def test_current_authority_cannot_change(field: str) -> None:
    with pytest.raises(ValueError):
        current(binding(), **{field: "f" * 64})


@pytest.mark.parametrize(
    "context",
    [
        ProductExecutionContext(UUID(int=9), UUID(int=2), "a" * 64),
        ProductExecutionContext(UUID(int=1), UUID(int=9), "a" * 64),
        ProductExecutionContext(UUID(int=1), UUID(int=2), "f" * 64),
    ],
)
def test_cross_account_attempt_or_request_is_rejected(
    context: ProductExecutionContext,
) -> None:
    with pytest.raises(ValueError):
        current(binding(), context=context)


@pytest.mark.parametrize("now", [NOW - timedelta(seconds=1), DEADLINE])
def test_current_execution_window_is_not_refreshed(now: datetime) -> None:
    with pytest.raises(ValueError):
        current(binding(), now=now)


@pytest.mark.parametrize(
    "authorization",
    [
        None,
        replace(session(), owner=UUID(int=9)),
        replace(session(), idle_deadline=DEADLINE - timedelta(seconds=1)),
    ],
)
def test_session_is_required_and_covers_exact_execution(
    authorization: BusinessSessionAuthorization | None,
) -> None:
    with pytest.raises(SessionAuthorizationRequired):
        current(binding(), authorization=authorization)


def test_purposes_are_exact_and_standing_permission_needs_finite_binding() -> None:
    value = binding()
    changed = CollectionPermission.model_validate(
        {**value.permission.model_dump(), "model_metrics": False}
    )
    with pytest.raises(ValueError):
        current(value, permission=changed)
    standing = CollectionPermission.model_validate(
        {**value.permission.model_dump(), "expires_at": None}
    )
    with pytest.raises(ValueError):
        binding(permission=standing)
    assert (
        binding(permission=standing.for_execution(DEADLINE)).permission.retention_until
        is None
    )


def test_only_undispatched_queue_omission_releases_supplier_request() -> None:
    value = binding()
    original = receipt(value)
    assert original.unavailable_request_units == 1
    assert original.dispatched_request_units == 0
    released = original.release(value, "source_queue_busy", DONE)
    assert released.unavailable_request_units == 0
    assert released.spent_usd_nano is None
    with pytest.raises(ValueError):
        released.dispatch(value, DONE)
    dispatched = original.dispatch(value, NOW)
    assert (
        dispatched.unavailable_request_units == dispatched.dispatched_request_units == 1
    )
    assert dispatched.spent_usd_nano is None
    with pytest.raises(ValueError):
        dispatched.release(value, "source_wait_expired", DONE)
    with pytest.raises(ValueError):
        dispatched.dispatch(value, DONE)


def test_acknowledged_no_response_consumes_unit_without_response() -> None:
    value = binding()
    closed = (
        receipt(value)
        .dispatch(value, NOW)
        .transport_failed(value, "gamalytic_timeout", DEADLINE + timedelta(seconds=1))
    )
    assert closed.unavailable_request_units == closed.dispatched_request_units == 1
    assert closed.observation is None
    assert isinstance(closed.outcome, GamalyticTransportOutcome)
    assert closed.outcome.provider_acceptance == "unknown"
    assert closed.spent_usd_nano == 0  # Exact explicitly included price, not HTTP.
    restored = GamalyticCollectionReceipt.model_validate_json(closed.model_dump_json())
    assert restored == closed
    assert "unavailable_request_units" not in closed.model_dump()
    assert restored.unavailable_request_units == 1
    with pytest.raises(ValueError):
        receipt(value).transport_failed(value, "gamalytic_timeout", DONE)
    with pytest.raises(ValueError):
        closed.release(value, "source_wait_expired", DONE)


@pytest.mark.parametrize(
    "status,reason",
    [
        (404, "gamalytic_unavailable"),
        (429, "gamalytic_rate_limited"),
        (503, "gamalytic_upstream"),
        (200, "gamalytic_response_invalid"),
        (200, "gamalytic_timeout"),
    ],
)
def test_ordinary_failure_is_known_and_does_not_refund_dispatch(
    status: int, reason: GamalyticOrdinaryFailure
) -> None:
    value = binding()
    failed = observed(value, status=status).fail(value, reason, DONE)
    assert failed.state == "settled"
    assert failed.unavailable_request_units == failed.dispatched_request_units == 1
    assert failed.outcome and failed.outcome.kind == "ordinary_failure"


@pytest.mark.parametrize("status", [400, 401, 403])
@pytest.mark.parametrize("reason", ["gamalytic_timeout", "gamalytic_response_invalid"])
def test_request_or_permission_rejection_never_becomes_ordinary_loss(
    status: int, reason: GamalyticOrdinaryFailure
) -> None:
    value = binding()
    prior = observed(value, status=status)
    with pytest.raises(ValueError):
        prior.fail(value, reason, DONE)
    assert prior.spent_usd_nano is None
    assert prior.state == "returned"


@pytest.mark.parametrize(
    "status,reason",
    [
        (200, "gamalytic_rate_limited"),
        (500, "gamalytic_unavailable"),
        (404, "gamalytic_upstream"),
    ],
)
def test_failure_reason_matches_observed_response(
    status: int, reason: GamalyticOrdinaryFailure
) -> None:
    value = binding()
    with pytest.raises(ValueError):
        observed(value, status=status).fail(value, reason, DONE)


def test_projection_counts_only_permitted_substantive_content() -> None:
    value = binding()
    saved = snapshot(
        value,
        ',"description":"A short overview","copiesSold":0,"owners":2,'
        '"players":1,"avgPlaytime":3,"revenue":5,"totalRevenue":6',
    )
    projected = observed(value, size=saved.response_bytes).project(value, saved, DONE)
    assert isinstance(projected.outcome, GamalyticProjectionOutcome)
    assert projected.outcome.model_text_available
    assert projected.outcome.model_metric_count == 4  # Never infer monetary currency.
    assert projected.spent_usd_nano == 0
    assert projected.unavailable_request_units == 1
    identity = snapshot(value)
    identity_only = observed(value, size=identity.response_bytes).project(
        value, identity, DONE
    )
    assert isinstance(identity_only.outcome, GamalyticProjectionOutcome)
    assert not identity_only.outcome.model_text_available
    assert identity_only.outcome.model_metric_count == 0


def test_stored_content_without_model_purpose_is_not_model_evidence() -> None:
    original = binding()
    permission = CollectionPermission.model_validate(
        {
            **original.permission.model_dump(),
            "model_text": False,
            "model_metrics": False,
        }
    )
    value = binding(permission=permission)
    saved = snapshot(value, ',"description":"An overview","owners":1')
    result = observed(value, size=saved.response_bytes).project(value, saved, DONE)
    assert isinstance(result.outcome, GamalyticProjectionOutcome)
    assert not result.outcome.model_text_available
    assert result.outcome.model_metric_count == 0


@pytest.mark.parametrize(
    "change", ["request", "time", "bytes", "partial", "status", "expired"]
)
def test_projection_requires_exact_complete_current_response(change: str) -> None:
    value = binding()
    saved = snapshot(value)
    if change == "request":
        saved = GamalyticDetailSnapshot.model_validate(
            {
                **saved.model_dump(),
                "request": {"subject_id": "other", "steam_app_id": 12345},
            }
        )
    if change == "time":
        saved = GamalyticDetailSnapshot.model_validate(
            {**saved.model_dump(), "retrieved_at": NOW - timedelta(seconds=1)}
        )
    prior = observed(
        value,
        size=saved.response_bytes + int(change == "bytes"),
        complete=change != "partial",
        status=503 if change == "status" else 200,
    )
    with pytest.raises(ValueError):
        prior.project(value, saved, DEADLINE if change == "expired" else DONE)


def test_oversize_rejection_records_chunk_without_qualifying_evidence() -> None:
    value = binding()
    prior = observed(value, size=GAMALYTIC_DETAIL_BYTES + 8192, complete=False)
    failed = prior.fail(value, "gamalytic_response_invalid", DONE)
    assert failed.observation and failed.observation.received_bytes == 270336
    with pytest.raises(ValueError):
        observed(value, size=GAMALYTIC_DETAIL_BYTES + 8193, complete=False)


def test_recording_after_expiry_does_not_allow_publication_or_redispatch() -> None:
    value = binding()
    dispatched = receipt(value).dispatch(value, NOW)
    saved = snapshot(value)
    late = dispatched.observe(
        CollectionObservation(
            status_code=200,
            received_bytes=saved.response_bytes,
            body_complete=True,
            elapsed_ms=100,
        ),
        DEADLINE,
    )
    assert late.state == "returned" and late.spent_usd_nano is None
    with pytest.raises(ValueError):
        late.project(value, saved, DEADLINE)
    with pytest.raises(ValueError):
        late.dispatch(value, DEADLINE)


def test_foreign_binding_and_backwards_time_cannot_close_receipt() -> None:
    value = binding()
    prior = observed(value)
    with pytest.raises(ValueError):
        prior.fail(binding(attempt_id=UUID(int=9)), "gamalytic_timeout", DONE)
    with pytest.raises(ValueError):
        prior.fail(value, "gamalytic_timeout", NOW)


@pytest.mark.parametrize("field", ["binding_sha256", "state", "updated_at"])
def test_missing_receipt_identity_is_not_defaulted(field: str) -> None:
    data = receipt(binding()).model_dump()
    del data[field]
    with pytest.raises(ValidationError):
        GamalyticCollectionReceipt.model_validate(data)


@pytest.mark.parametrize(
    "changes",
    [
        {"state": "settled", "spent_usd_nano": 0},
        {"state": "released"},
        {"spent_usd_nano": 0},
        {"dispatched_request_units": 0},
    ],
)
def test_uncertain_or_missing_outcomes_cannot_be_forged_as_known(
    changes: dict[str, Any],
) -> None:
    with pytest.raises(ValidationError):
        GamalyticCollectionReceipt.model_validate(
            {**receipt(binding()).model_dump(), **changes}
        )
