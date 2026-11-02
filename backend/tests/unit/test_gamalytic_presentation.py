"""Saved commercial report material; synthetic projections, no provider calls."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.gamalytic_allowance import (
    GamalyticAllowanceReservation,
)
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.gamalytic_presentation import (
    CommercialChannel,
    GamalyticMetricPresentation,
    GamalyticPresentation,
    present_gamalytic_phase,
)
from game_market_intel.sources.gamalytic_detail import project_gamalytic_detail

if TYPE_CHECKING:
    from test_gamalytic_phase_binding import Kind, phase
else:
    from tests.unit.test_gamalytic_phase_binding import Kind, phase

FIELDS: dict[str, object] = {
    "description": "A precision platformer with a mountain-climbing story.",
    "copiesSold": 12,
    "players": 15,
    "owners": 0,
    "avgPlaytime": 1.25,
    "revenue": 1234,
    "totalRevenue": 5678,
}


def saved(
    kind: Kind = "target",
    *,
    fields: dict[str, object] | None = None,
    permission: dict[str, Any] | None = None,
    states: tuple[str, ...] = (),
    phase_binding: GamalyticPhaseBinding | None = None,
) -> GamalyticPhaseResult:
    original = phase(kind) if phase_binding is None else phase_binding
    changed = original.model_dump()
    calls = (
        [changed["preview"]["collection"]]
        if kind == "target"
        else [row["collection"] for row in changed["preview"]["subjects"]]
    )
    for call in calls:
        if call is not None:
            call["permission"].update(permission or {})
    bound = GamalyticPhaseBinding.model_validate(changed)
    rows = []
    for index, call in enumerate(bound.calls):
        state = states[index] if states else "projection"
        start = call.created_at
        sent, received, completed = (start + timedelta(seconds=n) for n in (1, 2, 4))
        initial = GamalyticCollectionRecord.start(
            call,
            GamalyticAllowanceReservation(
                operation_id=call.operation_id,
                owner_user_id=call.owner_user_id,
                attempt_id=call.attempt_id,
                binding_sha256=call.sha256,
                allowance_sha256=call.supplier_allowance_sha256,
                state="denied" if state == "denied" else "reserved",
                revision=1,
                created_at=start,
                updated_at=start,
                dispatched_at=None,
                closed_at=start if state == "denied" else None,
            ),
        )
        if state == "denied":
            rows.append(initial)
            continue
        quota = initial.allowance
        if state == "queue":
            receipt = initial.receipt.release(call, "source_wait_expired", sent)
            quota = GamalyticAllowanceReservation.model_validate(
                {
                    **quota.model_dump(),
                    "state": "released",
                    "revision": 2,
                    "updated_at": sent,
                    "closed_at": sent,
                }
            )
            rows.append(
                GamalyticCollectionRecord(
                    binding=call,
                    revision=2,
                    receipt=receipt,
                    allowance=quota,
                    snapshot=None,
                )
            )
            continue
        receipt = initial.receipt.dispatch(call, sent)
        snapshot = None
        quota = GamalyticAllowanceReservation.model_validate(
            {
                **quota.model_dump(),
                "state": "finished",
                "revision": 3,
                "updated_at": received,
                "closed_at": received,
                "dispatched_at": sent,
            }
        )
        if state == "transport":
            receipt = receipt.transport_failed(call, "gamalytic_timeout", received)
        else:
            data = {
                "steamId": str(call.request.steam_app_id),
                "itemType": "game",
                "name": "Synthetic commercial title",
                **(FIELDS if fields is None else fields),
            }
            body = json.dumps(data).encode()
            receipt = receipt.observe(
                CollectionObservation(
                    status_code=503 if state == "failure" else 200,
                    received_bytes=len(body),
                    body_complete=True,
                    elapsed_ms=15,
                ),
                received,
            )
            if state == "failure":
                receipt = receipt.fail(call, "gamalytic_upstream", completed)
            else:
                snapshot = project_gamalytic_detail(
                    body, call.request, start + timedelta(seconds=3)
                )
                receipt = receipt.project(call, snapshot, completed)
        rows.append(
            GamalyticCollectionRecord(
                binding=call,
                revision=3 if state == "transport" else 4,
                receipt=receipt,
                allowance=quota,
                snapshot=snapshot,
            )
        )
    return GamalyticPhaseResult(
        binding=bound,
        records=tuple(rows),
        completed_at=bound.preview.phase.started_at + timedelta(seconds=5),
    )


def view(
    value: GamalyticPhaseResult,
    channel: CommercialChannel = "web",
    now: datetime | None = None,
) -> GamalyticPresentation:
    return present_gamalytic_phase(
        value,
        owner_user_id=value.binding.owner_user_id,
        channel=channel,
        now=now or value.completed_at,
        check=lambda: None,
    )


@pytest.mark.parametrize("channel", ["web", "pdf", "model"])
def test_exact_fields_units_and_provenance_without_private_execution_data(
    channel: CommercialChannel,
) -> None:
    value = saved()
    result = view(value, channel)
    row = result.subjects[0]
    assert row.state == "available" and row.source and row.description
    assert row.description.text == FIELDS["description"]
    assert row.description.extent == "short_description"
    assert [(m.estimate.field, m.estimate.value, m.unit) for m in row.metrics] == [
        ("copiesSold", Decimal(12), "copies"),
        ("players", Decimal(15), "players"),
        ("owners", Decimal(0), "owners"),
        ("avgPlaytime", Decimal("1.25"), "hours"),
    ]
    assert row.metrics[-1].section == "playing_investment"
    assert all(m.section == "commercial_performance" for m in row.metrics[:-1])
    assert {g.field: g.reason for g in row.field_gaps} == {
        "revenue": "currency_unverified",
        "totalRevenue": "currency_unverified",
    }
    assert row.source.provider_as_of == row.source.geographic_coverage == "not_supplied"
    assert row.source.retrieved_at < result.completed_at
    assert row.source.capture_extent == "bounded_projection_only"
    encoded = result.model_dump_json()
    for forbidden in (
        "authorization_reference",
        "owner_user_id",
        "attempt_id",
        "operation_id",
        "allowance",
        "spent_usd",
        "api_key",
        '"value":"1234"',
        '"value":"5678"',
    ):
        assert forbidden not in encoded
    reopened = GamalyticPhaseResult.model_validate_json(value.model_dump_json())
    assert view(reopened, channel) == result
    assert GamalyticPresentation.model_validate_json(encoded) == result


@pytest.mark.parametrize("channel", ["web", "pdf"])
def test_reader_survives_execution_expiry_with_manual_delete_custody(
    channel: CommercialChannel,
) -> None:
    value = saved(permission={"retention_until": None})
    permission = value.records[0].binding.permission
    assert permission.expires_at
    assert view(value, channel, permission.expires_at + timedelta(days=400)) == view(
        value, channel
    )


def test_expired_execution_is_not_a_new_model_use_grant() -> None:
    value = saved()
    expiry = value.records[0].binding.permission.expires_at
    assert expiry
    with pytest.raises(ValueError, match="model-use"):
        view(value, "model", expiry)


@pytest.mark.parametrize("channel", ["web", "pdf"])
def test_external_retention_is_not_extended(channel: CommercialChannel) -> None:
    original = phase("target")
    expiry = original.calls[0].permission.expires_at
    assert expiry
    retention = expiry + timedelta(days=1)
    value = saved(permission={"retention_until": retention})
    row = view(value, channel, retention).subjects[0]
    assert row.state == "withheld" and row.reason == "retention_expired"
    assert row.source is None and row.description is None and not row.metrics


@pytest.mark.parametrize("purpose,channel", [("display", "web"), ("export", "pdf")])
def test_reader_purpose_mask_does_not_leak_text_or_values(
    purpose: str,
    channel: CommercialChannel,
) -> None:
    value = saved(permission={purpose: False})
    row = view(value, channel).subjects[0]
    assert row.state == "withheld" and row.reason == "purpose_withheld"
    assert row.source is None and row.description is None and not row.metrics
    other: CommercialChannel = "pdf" if channel == "web" else "web"
    assert view(value, other).subjects[0].description is not None


def test_model_text_and_metrics_have_independent_permissions() -> None:
    numbers = view(saved(permission={"model_text": False}), "model").subjects[0]
    assert numbers.description is None and len(numbers.metrics) == 4
    assert numbers.source and numbers.source.name is None
    text = view(saved(permission={"model_metrics": False}), "model").subjects[0]
    assert text.description and not text.metrics
    assert all(g.reason == "purpose_withheld" for g in text.field_gaps)
    neither = view(
        saved(permission={"model_text": False, "model_metrics": False}), "model"
    ).subjects[0]
    assert neither.state == "withheld" and neither.source is None


def test_identity_and_unknown_currency_do_not_become_substantive_metrics() -> None:
    identity = view(saved(fields={})).subjects[0]
    assert identity.state == "no_qualified_material"
    assert not identity.metrics and identity.description is None
    assert len(identity.field_gaps) == 7
    money = view(saved(fields={"revenue": 20, "totalRevenue": 25})).subjects[0]
    assert money.state == "no_qualified_material" and not money.metrics


def test_zero_null_missing_and_invalid_are_distinct() -> None:
    row = view(
        saved(fields={"owners": 0, "players": None, "copiesSold": True})
    ).subjects[0]
    assert [(m.estimate.field, m.estimate.value) for m in row.metrics] == [
        ("owners", Decimal(0))
    ]
    gaps = {g.field: g.reason for g in row.field_gaps}
    assert gaps["players"] == "null" and gaps["copiesSold"] == "invalid"
    assert gaps["avgPlaytime"] == "not_returned"


@pytest.mark.parametrize(
    "state,reason",
    [
        ("failure", "gamalytic_upstream"),
        ("transport", "gamalytic_timeout"),
        ("denied", "supplier_allowance_exhausted"),
        ("queue", "source_wait_expired"),
    ],
)
def test_one_source_gap_preserves_independent_subjects(state: str, reason: str) -> None:
    result = view(saved("comparisons", states=("projection", state, "projection")))
    first, middle, last = result.subjects
    assert first.description is not None and last.description is not None
    assert middle.reason == reason and middle.source is None and not middle.metrics
    assert middle.state == (
        "not_collected" if state in {"denied", "queue"} else "failed"
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("unit", "players"),
        ("locator", "/revenue"),
        ("section", "playing_investment"),
    ],
)
def test_metric_cannot_be_relabelled(field: str, value: str) -> None:
    metric = view(saved()).subjects[0].metrics[0]
    changed = {**metric.model_dump(), field: value}
    with pytest.raises(ValueError):
        GamalyticMetricPresentation.model_validate(changed)


@pytest.mark.parametrize("case", ["owner", "future", "access", "channel"])
def test_owner_time_and_current_access_are_independent_guards(case: str) -> None:
    value = saved()
    check = Mock(
        side_effect=PermissionError("synthetic revoked") if case == "access" else None
    )
    arguments: dict[str, Any] = {
        "owner_user_id": UUID(int=9)
        if case == "owner"
        else value.binding.owner_user_id,
        "channel": "other" if case == "channel" else "web",
        "now": value.completed_at - timedelta(seconds=1)
        if case == "future"
        else value.completed_at,
        "check": check,
    }
    with pytest.raises((ValueError, PermissionError)):
        present_gamalytic_phase(value, **arguments)
    assert check.call_count == 1


def test_no_call_identity_and_discovery_gaps_survive_readback() -> None:
    for kind in ("target", "comparisons"):
        value = saved(kind)
        changed = value.model_dump()
        changed["records"] = ()
        if kind == "target":
            changed["binding"]["preview"].update(
                collection=None, omission="missing_steam_identity"
            )
        else:
            changed["binding"]["preview"].update(
                subjects=(), discovery_unavailable=True
            )
        result = view(GamalyticPhaseResult.model_validate(changed))
        if kind == "target":
            assert result.subjects[0].reason == "missing_steam_identity"
        else:
            assert result.discovery_unavailable and not result.subjects
