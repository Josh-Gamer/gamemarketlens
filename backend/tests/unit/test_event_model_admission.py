"""Offline mixed-source admission: no provider, database or paid request."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.event_model_input import PreparedEventInput
from game_market_intel.research_reports.news_provider import NewsModelBinding
from game_market_intel.research_reports.providers.openai_provider import _load_prompt
from game_market_intel.storage.postgresql import event_model_fees as sql
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.news_cost_execution import (
    PostgresqlNewsModelCostRepository,
)
from game_market_intel.storage.postgresql.news_model_admission import NewsModelAdmission

if TYPE_CHECKING:
    from test_daily_product_execution import transaction
    from test_event_model_input import acquire, prepared, verified
    from test_owned_official_web import Probe
else:
    from tests.unit.test_daily_product_execution import transaction
    from tests.unit.test_event_model_input import acquire, prepared, verified
    from tests.unit.test_owned_official_web import Probe


def setup() -> tuple[Probe, PreparedEventInput, Any, Any, Any]:
    probe = Probe()
    collected = acquire(probe)
    value = prepared(
        probe,
        replace(
            collected,
            search=verified(collected.search),
            extraction=verified(collected.extraction),
        ),
    )
    unit, queue = transaction(), Mock()
    opened: list[bool] = []

    def enter() -> Any:
        opened.append(True)
        return unit

    unit.__enter__.side_effect = enter
    unit.__exit__.side_effect = lambda *_: (opened.pop(), False)[1]
    unit.news_model_cost.reserve.side_effect = lambda p, op: p.model_binding(
        op, now=probe.now()
    )

    def wait(*_: Any, **__: Any) -> None:
        assert not opened and unit.commit.call_count == 1
        unit.news_model_cost.reserve.assert_not_called()

    queue.acquire.side_effect = wait
    return probe, value, unit, Mock(return_value=unit), queue


def test_mixed_queue_commits_same_product_and_original_scope() -> None:
    probe, value, unit, factory, queue = setup()
    with probe.scope():
        reserved = NewsModelAdmission(factory, queue, clock=probe.now).reserve(value)
    assert reserved.binding.version == "news-model-binding-v2"
    assert reserved.binding.scope == value.scope
    assert reserved.operation.product == probe.worker.product
    assert reserved.operation.authorization == probe.worker.authorization
    assert reserved.records == value.records
    assert unit.commit.call_count == 2
    queue.cancel.assert_not_called()
    unit.model_executions.record.assert_not_called()
    assert all(row.credits is None for row in value.web)


@pytest.mark.parametrize("fault", ["reserve", "commit", "cancel"])
def test_mixed_failure_never_exposes_a_dispatch_capability(fault: str) -> None:
    probe, value, unit, factory, queue = setup()
    if fault == "reserve":
        unit.news_model_cost.reserve.side_effect = RuntimeError("synthetic")
    elif fault == "commit":
        unit.commit.side_effect = [None, RuntimeError("lost acknowledgement")]
    else:
        unit.news_model_cost.reserve.side_effect = ResearchCostUnavailable()
        queue.cancel.side_effect = RuntimeError("unknown cleanup")
    error = ResearchCostUnavailable if fault == "reserve" else ResearchCostUncertain
    with probe.scope(), pytest.raises(error):
        NewsModelAdmission(factory, queue, clock=probe.now).reserve(value)
    assert queue.acquire.call_count == 1
    assert queue.cancel.call_count == int(fault != "commit")
    unit.model_executions.record.assert_not_called()


def test_wait_expiry_does_not_rebase_phase_or_acquire_a_ticket() -> None:
    probe, value, unit, factory, queue = setup()
    late = value.scope.phase_deadline_at - timedelta(seconds=629)
    with probe.scope(), pytest.raises(ValueError, match="budget"):
        NewsModelAdmission(factory, queue, clock=lambda: late).reserve(value)
    factory.assert_not_called()
    queue.acquire.assert_not_called()


@pytest.mark.parametrize("digest_ok", [False, True])
def test_repository_recaptures_on_database_clock_and_requires_exact_receipt(
    digest_ok: bool,
) -> None:
    probe, value, _unit, _factory, _queue = setup()
    operation = UUID(int=887)
    stamp = probe.now() + timedelta(seconds=3)
    binding = value.model_binding(operation, now=stamp)
    session = MagicMock(spec=Session)
    session.scalar.side_effect = [stamp, binding.sha256 if digest_ok else "0" * 64]
    repo = PostgresqlNewsModelCostRepository(session, value.scope.owner_user_id, Mock())
    if digest_ok:
        assert repo.reserve(value, operation) == binding
    else:
        with pytest.raises(ResearchCostUnavailable):
            repo.reserve(value, operation)
    payload = session.scalar.call_args.args[1]["binding"]
    assert NewsModelBinding.model_validate_json(payload).scope == value.scope
    assert payload == canonical(binding)
    session.commit.assert_not_called()


def test_native_prompt_seals_match_loaded_prompts() -> None:
    assert sql.EVENT_PROMPTS == tuple(
        hashlib.sha256(_load_prompt(name).encode()).hexdigest()
        for name in ("news_events_v2.txt", "news_review_v2.txt")
    )
