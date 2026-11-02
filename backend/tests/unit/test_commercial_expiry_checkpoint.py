"""Late source closure preserves original clocks and the product budget."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.product_job_checkpoint import (
    CompletedProductPhase,
    ProductJobCheckpoint,
)

if TYPE_CHECKING:
    from test_commercial_product_phases import checkpoint, planned
else:
    from tests.unit.test_commercial_product_phases import checkpoint, planned


@pytest.mark.parametrize("prefix", [1, 4])
def test_source_closure_can_be_late_without_changing_the_entered_clock(
    prefix: int,
) -> None:
    original = checkpoint(planned(), prefix=prefix, entered=False)
    row = original.completed[-1]
    late = CompletedProductPhase.model_validate(
        {**row.model_dump(), "completed_at": row.deadline_at + timedelta(seconds=1)}
    )
    result = ProductJobCheckpoint.model_validate(
        {**original.model_dump(), "completed": (*original.completed[:-1], late)}
    )
    assert result.execution_deadline == original.execution_deadline
    assert result.inventory == original.inventory
    assert result.completed[-1].deadline_at == row.deadline_at
    # Typed metadata alone grants neither a handoff nor a source/model dispatch.


@pytest.mark.parametrize("prefix", [2, 3, 5, 6, 7])
def test_other_phases_cannot_be_marked_complete_after_their_deadlines(
    prefix: int,
) -> None:
    original = checkpoint(planned(), prefix=prefix, entered=False)
    row = original.completed[-1]
    with pytest.raises(ValueError):
        CompletedProductPhase.model_validate(
            {**row.model_dump(), "completed_at": row.deadline_at}
        )


@pytest.mark.parametrize("prefix", [1, 4])
def test_source_completion_never_outlives_the_original_product(prefix: int) -> None:
    original = checkpoint(planned(), prefix=prefix, entered=False)
    row = original.completed[-1]
    late = CompletedProductPhase.model_validate(
        {**row.model_dump(), "completed_at": original.execution_deadline}
    )
    with pytest.raises(ValueError, match="product clock"):
        ProductJobCheckpoint.model_validate(
            {**original.model_dump(), "completed": (*original.completed[:-1], late)}
        )


def test_late_target_does_not_implicitly_spend_protected_tail_headroom() -> None:
    original = checkpoint(planned(), prefix=1)
    row = original.completed[0]
    late = CompletedProductPhase.model_validate(
        {**row.model_dump(), "completed_at": row.deadline_at + timedelta(seconds=1)}
    )
    following = original.current
    assert following is not None
    shifted = following.model_copy(
        update=dict(
            started_at=late.completed_at,
            deadline_at=late.completed_at
            + (following.deadline_at - following.started_at),
        )
    )
    with pytest.raises(ValueError, match="headroom"):
        ProductJobCheckpoint.model_validate(
            {**original.model_dump(), "completed": (late,), "current": shifted}
        )
