"""Recorded product execution for reading; never an accounting-success verdict."""

from __future__ import annotations

from typing import Literal

from game_market_intel.daily_product_usage import ProductAttempt

type ReadingOutcome = Literal["outputs_received", "interrupted"]


def saved_reading_outcome(attempt: ProductAttempt) -> ReadingOutcome | None:
    """Require saved original and local receipts; recovered fees prove no output."""
    if (
        attempt.closed_at is None
        or attempt.original is None
        or attempt.result is not None
        or any(
            row.state in {"uncertain", "unconfirmed"}
            or row.reconciled_at is not None
            or row.late_invocation_observed_at is not None
            for row in attempt.stages
        )
    ):
        return None
    if all(row.state in {"settled", "native_language"} for row in attempt.stages):
        return "outputs_received"
    return "interrupted"
