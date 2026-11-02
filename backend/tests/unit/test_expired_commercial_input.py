"""Expired scope reconstruction keeps current guards and original dispatch clocks."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.expired_commercial_input import (
    reconstruct_expired_commercial_scope,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext

if TYPE_CHECKING:
    from test_automatic_gamalytic_comparisons import case
    from test_automatic_gamalytic_input import snapshot
    from test_automatic_gamalytic_target import Inputs, inputs
    from test_gamalytic_phase_binding import Kind
    from test_owned_commercial_phase import news_document
else:
    from tests.unit.test_automatic_gamalytic_comparisons import case
    from tests.unit.test_automatic_gamalytic_input import snapshot
    from tests.unit.test_automatic_gamalytic_target import Inputs, inputs
    from tests.unit.test_gamalytic_phase_binding import Kind
    from tests.unit.test_owned_commercial_phase import news_document


def captured(kind: Kind) -> tuple[Inputs, object, GamalyticPhaseBinding]:
    target = inputs()
    if kind == "target":
        return (
            target,
            snapshot(target),
            GamalyticPhaseBinding.bind(target.execution, target.bind()),
        )
    comparison = case()
    plan = comparison.source.execution
    value = replace(
        target,
        execution=plan,
        attempt=comparison.source.attempt,
        checkpoint=comparison.checkpoint,
        current_policy=plan.policy,
        quote=ProductJobQuote.automatic(plan),
        authorization=comparison.authorization,
    )
    return (
        value,
        news_document(comparison.source),
        GamalyticPhaseBinding.bind(plan, comparison.bind()),
    )


def reconstruct(value: Inputs, raw: object, now: datetime) -> GamalyticPhaseBinding:
    return reconstruct_expired_commercial_scope(
        raw,
        value.execution,
        value.attempt,
        value.checkpoint,
        value.context,
        value.quote,
        value.stored,
        value.current_policy,
        authorization=value.authorization,
        now=now,
    )


@pytest.mark.parametrize("kind", ["target", "comparisons"])
@pytest.mark.parametrize("delay", [0, 30])
def test_reconstruction_preserves_exact_inventory_and_cannot_dispatch(
    kind: Kind, delay: int
) -> None:
    value, raw, expected = captured(kind)
    now = expected.preview.phase.deadline_at + timedelta(seconds=delay)
    reconstructed = reconstruct(value, raw, now)
    assert reconstructed == expected
    assert reconstructed.sha256 == expected.sha256
    assert value.attempt.closed_at is None and value.attempt.result is None
    assert not value.attempt.successful_report
    for call in reconstructed.calls:
        with pytest.raises(ValueError, match="current authority"):
            call.require_current(
                value.context,
                parent_execution_sha256=value.execution.sha256,
                policy_sha256=value.current_policy.sha256,
                identity_sha256=call.identity_sha256,
                supplier_allowance_sha256=call.supplier_allowance_sha256,
                permission=call.permission,
                authorization=value.authorization,
                now=now,
            )


@pytest.mark.parametrize("kind", ["target", "comparisons"])
@pytest.mark.parametrize(
    "guard",
    ["session", "missing_session", "foreign_session", "policy", "owner", "request"],
)
def test_actual_current_authority_is_not_rewound_to_phase_start(
    kind: Kind, guard: str
) -> None:
    value, raw, expected = captured(kind)
    now = expected.preview.phase.deadline_at
    authorization = value.authorization
    assert authorization
    if guard == "session":
        value = replace(
            value,
            authorization=replace(authorization, deadline=now),
        )
    elif guard == "missing_session":
        value = replace(value, authorization=None)
    elif guard == "foreign_session":
        value = replace(
            value,
            authorization=replace(authorization, owner=UUID(int=99)),
        )
    elif guard == "policy":
        value = replace(
            value,
            current_policy=value.current_policy.model_copy(
                update={"revision": value.current_policy.revision + 1}
            ),
        )
    elif guard == "owner":
        value = replace(
            value,
            context=ProductExecutionContext(
                UUID(int=99), value.context.attempt_id, value.context.request_sha256
            ),
        )
    else:
        value = replace(
            value,
            context=ProductExecutionContext(
                value.context.owner_user_id, value.context.attempt_id, "f" * 64
            ),
        )
    with pytest.raises((ValueError, SessionAuthorizationRequired)):
        reconstruct(value, raw, now)


@pytest.mark.parametrize("kind", ["target", "comparisons"])
@pytest.mark.parametrize("when", ["active", "product_expired", "closed"])
def test_scope_is_only_reconstructed_for_an_expired_unfinished_phase(
    kind: Kind, when: str
) -> None:
    value, raw, expected = captured(kind)
    now = expected.preview.phase.deadline_at
    if when == "active":
        now -= timedelta(microseconds=1)
    elif when == "product_expired":
        now = value.checkpoint.execution_deadline
    else:
        value = replace(
            value, attempt=value.attempt.model_copy(update={"closed_at": now})
        )
    with pytest.raises(ValueError):
        reconstruct(value, raw, now)


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_missing_or_foreign_snapshot_cannot_be_used_to_invent_an_omission(
    kind: Kind,
) -> None:
    value, raw, expected = captured(kind)
    assert isinstance(raw, dict)
    now = expected.preview.phase.deadline_at
    foreign = inputs(owner=2)
    snapshots: tuple[dict[str, object], ...] = (
        {},
        {**raw, "attempt": foreign.attempt.model_dump(mode="json")},
    )
    for invalid in snapshots:
        with pytest.raises(ValueError):
            reconstruct(value, invalid, now)
