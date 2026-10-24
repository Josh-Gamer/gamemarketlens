"""Synthetic recovery checks retain liabilities on every unproven outcome."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.automatic_model_recovery import (
    RecoveryCheck,
    RecoveryLease,
    ResponseLookupInvalid,
    ResponseLookupMissing,
    check_response,
)
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
    current_cost_policy,
)
from game_market_intel.research_reports.model_execution import (
    ExecutionKind,
    ModelRequestBinding,
)

NOW = datetime(2026, 10, 7, 20, tzinfo=UTC)


def lease(kind: ExecutionKind = "research") -> RecoveryLease:
    policy = current_cost_policy(synthetic=True)
    return RecoveryLease(
        lease_id=UUID(int=91),
        kind=kind,
        binding=ModelRequestBinding(
            operation_id=UUID(int=92),
            stage="extraction",
            model=policy.model,
            request_sha256="a" * 64,
        ),
        policy=policy,
        response_id="resp_synthetic_recovery",
        attempt=1,
        expires_at=NOW + timedelta(seconds=60),
        deadline=NOW + timedelta(hours=24),
    )


def response() -> dict[str, Any]:
    selected = lease()
    return {
        "id": selected.response_id,
        "model": selected.binding.model,
        "status": "completed",
        "service_tier": "default",
        "metadata": {
            "gml_operation_id": str(selected.binding.operation_id),
            "gml_stage": selected.binding.stage,
            "gml_request_sha256": selected.binding.request_sha256,
        },
        "usage": {
            "input_tokens": 100,
            "output_tokens": 20,
            "total_tokens": 120,
            "input_tokens_details": {"cached_tokens": 5, "cache_write_tokens": 0},
            "output_tokens_details": {"reasoning_tokens": 0},
        },
        "instructions": "PRIVATE SYNTHETIC INPUT",
        "output": "PRIVATE SYNTHETIC OUTPUT",
    }


class Lookup:
    def __init__(self, value: object) -> None:
        self.value = value
        self.calls: list[tuple[str, str, float]] = []

    def retrieve(self, identifier: str, request_id: str, timeout: float) -> object:
        self.calls.append((identifier, request_id, timeout))
        if isinstance(self.value, Exception):
            raise self.value
        return self.value


@pytest.mark.parametrize("status", ["completed", "failed", "cancelled", "incomplete"])
@pytest.mark.parametrize("kind", ["research", "news"])
def test_terminal_usage_is_bound_and_minimal(status: str, kind: ExecutionKind) -> None:
    raw = response()
    raw["status"] = status
    selected = lease(kind)
    lookup = Lookup(raw)
    result = check_response(selected, lookup, clock=lambda: NOW)
    assert result.result == "terminal_usage"
    assert result.evidence is not None
    assert result.evidence.amount_usd_nano == selected.policy.usage_cost(
        "extraction", raw
    )
    assert result.evidence.amount_usd_nano > 0
    assert len(lookup.calls) == 1 and lookup.calls[0][0] == selected.response_id
    assert lookup.calls[0][2] == 20
    assert "PRIVATE" not in result.model_dump_json()
    assert "instructions" not in result.model_dump_json()
    assert "output" not in result.model_dump()


@pytest.mark.parametrize(
    "fault", ["id", "model", "operation", "stage", "hash", "extra"]
)
@pytest.mark.parametrize("kind", ["research", "news"])
def test_cross_task_response_never_becomes_usage(
    fault: str, kind: ExecutionKind
) -> None:
    raw = response()
    if fault in {"id", "model"}:
        raw[fault] = "wrong"
    elif fault == "extra":
        raw["metadata"]["extra"] = "wrong"
    else:
        field = {
            "operation": "gml_operation_id",
            "stage": "gml_stage",
            "hash": "gml_request_sha256",
        }[fault]
        raw["metadata"][field] = "wrong"
    result = check_response(lease(kind), Lookup(raw), clock=lambda: NOW)
    assert result == RecoveryCheck(result="binding_mismatch")


@pytest.mark.parametrize(
    "usage",
    [None, {}, {"input_tokens": True}, {"total_tokens": 0}],
)
@pytest.mark.parametrize("kind", ["research", "news"])
def test_terminal_without_valid_usage_is_not_zero(
    usage: object, kind: ExecutionKind
) -> None:
    raw = response()
    raw["usage"] = usage
    result = check_response(lease(kind), Lookup(raw), clock=lambda: NOW)
    assert result.result == "terminal_usage_missing"
    assert result.evidence is None and result.observation is not None
    assert result.observation.terminal


@pytest.mark.parametrize("status", ["queued", "in_progress"])
def test_pending_even_with_usage_is_not_settled(status: str) -> None:
    raw = response()
    raw["status"] = status
    result = check_response(lease(), Lookup(raw), clock=lambda: NOW)
    assert result.result == "pending" and result.evidence is None


@pytest.mark.parametrize(
    "error,expected",
    [
        (ResponseLookupMissing(), "not_found"),
        (ResponseLookupInvalid(), "invalid_response"),
        (TimeoutError("PRIVATE"), "transport_unavailable"),
        (RuntimeError("PRIVATE"), "transport_unavailable"),
    ],
)
@pytest.mark.parametrize("kind", ["research", "news"])
def test_failures_make_one_lookup_and_retain_unknown(
    error: Exception, expected: str, kind: ExecutionKind
) -> None:
    lookup = Lookup(error)
    result = check_response(lease(kind), lookup, clock=lambda: NOW)
    assert result.result == expected and result.evidence is None
    assert len(lookup.calls) == 1 and "PRIVATE" not in result.model_dump_json()


def test_expired_or_late_lease_cannot_settle_or_call_again() -> None:
    lookup = Lookup(response())
    expired = NOW + timedelta(seconds=60)
    assert (
        check_response(lease(), lookup, clock=lambda: expired).result
        == "local_deadline"
    )
    assert lookup.calls == []
    times = iter((NOW, expired))
    assert (
        check_response(lease(), lookup, clock=lambda: next(times)).result
        == "local_deadline"
    )
    assert len(lookup.calls) == 1


def test_short_remaining_deadline_caps_lookup() -> None:
    selected = lease().model_copy(update={"deadline": NOW + timedelta(seconds=3)})
    lookup = Lookup(response())
    assert (
        check_response(selected, lookup, clock=lambda: NOW).result == "terminal_usage"
    )
    assert lookup.calls[0][2] == 3


def test_inconsistent_result_and_attempt_limits_fail_closed() -> None:
    with pytest.raises(ValidationError):
        RecoveryCheck(result="terminal_usage")
    with pytest.raises(ValidationError):
        RecoveryCheck(result="pending")
    with pytest.raises(ValidationError):
        RecoveryLease.model_validate({**lease().model_dump(), "attempt": 5})


def test_frozen_legacy_and_calibrated_policies_keep_their_own_bounds() -> None:
    selected = lease()
    second_policy = calibrated_cost_policy(synthetic=True)
    second = selected.model_copy(update={"policy": second_policy})
    first_result = check_response(selected, Lookup(response()), clock=lambda: NOW)
    second_result = check_response(second, Lookup(response()), clock=lambda: NOW)
    assert first_result.evidence is not None and second_result.evidence is not None
    assert first_result.evidence.policy_sha256 != second_result.evidence.policy_sha256
    assert second_result.evidence.amount_usd_nano == second_policy.usage_cost(
        "extraction", response()
    )
