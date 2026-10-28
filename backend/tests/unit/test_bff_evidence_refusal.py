"""The real joint branch records refusal before its caller fences the product."""

from __future__ import annotations

import asyncio
from threading import get_ident
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast
from unittest.mock import AsyncMock
from uuid import UUID

import pytest

from game_market_intel.api.bff_direct_research_models import JointInsufficientData
from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
    DirectRequest,
)
from game_market_intel.product_job_execution import (
    current_product_job_execution,
    product_job_execution_scope,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.persistence_errors import PersistenceUnavailableError

if TYPE_CHECKING:
    from test_product_evidence_refusal import gaps
    from test_product_job_execution import claim
    from test_strategy_core import NOW
else:
    from tests.unit.test_product_evidence_refusal import gaps
    from tests.unit.test_product_job_execution import claim
    from tests.unit.test_strategy_core import NOW


@pytest.mark.parametrize("queued", [False, True])
@pytest.mark.parametrize("write_fails", [False, True])
def test_refusal_receipt_uses_current_worker_binding_before_return(
    queued: bool,
    write_fails: bool,
) -> None:
    value = claim()
    result = JointInsufficientData(outcomes=gaps())
    operation = UUID(int=81)
    main_thread = get_ident()
    calls: list[UUID] = []

    def record(context: object, run_id: UUID, outcomes: object) -> None:
        assert get_ident() != main_thread
        assert context == value.context and outcomes == result.outcomes
        current = current_product_job_execution(value.context.owner_user_id)
        assert current is not None and current.product == context
        calls.append(run_id)
        if write_fails:
            raise PersistenceUnavailableError()

    runtime = cast(
        BffDirectResearchRuntime,
        SimpleNamespace(
            require_available=lambda: None,
            controlled_research=None,
            _joint=SimpleNamespace(prepare=AsyncMock(return_value=result)),
            _cost_operation=SimpleNamespace(
                owner=value.context.owner_user_id, operation_id=operation
            ),
            _client=object(),
            _settings=SimpleNamespace(research_report_openai_model="synthetic"),
            history=SimpleNamespace(
                products=SimpleNamespace(
                    requests=SimpleNamespace(record_evidence_refusal=record)
                )
            ),
        ),
    )

    async def execute() -> object:
        return await BffDirectResearchRuntime._generate(
            runtime,
            "joint_game_evidence",
            cast(DirectRequest, object()),
        )

    if queued:
        with product_job_execution_scope(value.lease, value.authorization, now=NOW):
            if write_fails:
                with pytest.raises(PersistenceUnavailableError):
                    asyncio.run(execute())
            else:
                assert asyncio.run(execute()) is result
        assert calls == [operation]
    else:
        assert asyncio.run(execute()) is result
        assert calls == []
    assert current_product_job_execution(value.context.owner_user_id) is None


def test_queue_refusal_does_not_silently_skip_missing_product_service() -> None:
    value = claim()
    runtime = cast(
        BffDirectResearchRuntime,
        SimpleNamespace(
            require_available=lambda: None,
            controlled_research=None,
            _joint=SimpleNamespace(
                prepare=AsyncMock(return_value=JointInsufficientData(outcomes=gaps()))
            ),
            _cost_operation=SimpleNamespace(
                owner=value.context.owner_user_id, operation_id=UUID(int=81)
            ),
            _client=object(),
            _settings=SimpleNamespace(research_report_openai_model="synthetic"),
            history=SimpleNamespace(products=None),
        ),
    )
    with product_job_execution_scope(value.lease, value.authorization, now=NOW):
        with pytest.raises(ResearchCostUnavailable):
            asyncio.run(
                BffDirectResearchRuntime._generate(
                    runtime,
                    "joint_game_evidence",
                    cast(DirectRequest, object()),
                )
            )
