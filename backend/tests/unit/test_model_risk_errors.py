"""Only exact closed database rejection becomes a user-facing risk state."""

from types import SimpleNamespace

import pytest
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.model_risk_errors import (
    model_risk_rejection,
)


class _DatabaseFailure(Exception):
    def __init__(self, state: str, primary: str, detail: str) -> None:
        self.sqlstate = state
        self.diag = SimpleNamespace(message_primary=primary, message_detail=detail)


@pytest.mark.parametrize(
    "reason",
    [
        "owner_risk_pending",
        "risk_capacity",
        "busy",
        "disabled",
        "owner_risk_cooldown",
        "owner_risk_rate_limit",
        "risk_cooldown",
        "risk_budget",
    ],
)
def test_exact_risk_rejection_is_safe(reason: str) -> None:
    failure = DBAPIError(
        "private SQL",
        {"private": "input"},
        _DatabaseFailure("P0001", "Model risk admission unavailable.", reason),
    )
    rejection = model_risk_rejection(failure)
    assert rejection is not None and rejection.reason == reason
    assert "private" not in str(rejection)


@pytest.mark.parametrize(
    "state,primary,detail",
    [
        ("23505", "Model risk admission unavailable.", "risk_capacity"),
        ("P0001", "Another failure.", "risk_capacity"),
        ("P0001", "Model risk admission unavailable.", "private SQL detail"),
    ],
)
def test_unrecognized_database_failure_is_not_relabelled(
    state: str, primary: str, detail: str
) -> None:
    assert (
        model_risk_rejection(
            DBAPIError(None, None, _DatabaseFailure(state, primary, detail))
        )
        is None
    )
    assert model_risk_rejection(ValueError(detail)) is None
