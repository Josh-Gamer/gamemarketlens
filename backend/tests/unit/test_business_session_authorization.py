"""Frozen credential proof, distinct refusal and dispatch commit boundaries."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Literal
from uuid import uuid4

import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
    current_authorization,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    ResearchCostOperation,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportOwnerUnavailableError,
)

if TYPE_CHECKING:
    from test_research_cost_policy import synthetic_policy
else:
    from tests.unit.test_research_cost_policy import synthetic_policy


def test_refusal_reaches_both_public_boundaries_without_constructor_error() -> None:
    error = SessionAuthorizationRequired()
    assert isinstance(error, AutomaticReportOwnerUnavailableError)
    assert isinstance(error, ResearchCostUnavailable)
    assert not isinstance(error, ResearchCostUncertain)
    assert str(error) == "Session authentication required."


def test_nested_request_scopes_restore_without_substituting_same_owner_session() -> (
    None
):
    owner = uuid4()
    first = BusinessSessionAuthorization(
        owner, uuid4(), b"A" * 32, datetime(2030, 1, 1, tzinfo=UTC)
    )
    second = BusinessSessionAuthorization(owner, uuid4(), b"B" * 32, first.deadline)
    assert current_authorization() is None
    with authorization_scope(first):
        with authorization_scope(second):
            assert current_authorization() is second
        assert current_authorization() is first
    assert current_authorization() is None


@pytest.mark.parametrize(
    "failure", ["refusal", "before_commit", "commit", "after_commit"]
)
def test_dispatch_preserves_frozen_proof_and_distinguishes_uncertain(
    failure: str,
) -> None:
    proof = BusinessSessionAuthorization(
        uuid4(), uuid4(), b"A" * 32, datetime(2030, 1, 1, tzinfo=UTC)
    )
    operation = ResearchCostOperation(
        uuid4(), proof.owner, synthetic_policy(), authorization=proof
    )
    commits = []

    class Unit:
        def __init__(self) -> None:
            self.research_cost = self
            self.daily_products = self

        def lock_execution(self, *, required: bool) -> None:
            assert not required
            assert current_authorization() is proof

        def __enter__(self) -> Unit:
            assert current_authorization() is proof
            return self

        def __exit__(self, *_args: object) -> Literal[False]:
            if failure == "after_commit":
                raise RuntimeError("synthetic close uncertainty")
            return False

        def command(self, *_args: object, **_kwargs: Any) -> dict[str, str]:
            assert current_authorization() is proof
            if failure == "refusal":
                raise SessionAuthorizationRequired()
            if failure == "before_commit":
                raise RuntimeError("synthetic definite precommit failure")
            return {"outcome": "authorized"}

        def commit(self) -> None:
            commits.append(True)
            if failure == "commit":
                raise RuntimeError("synthetic commit response lost")

    unit = Unit()
    admission = ResearchCostAdmission(lambda _owner: unit)  # type: ignore[arg-type,return-value]
    replacement = BusinessSessionAuthorization(
        proof.owner, uuid4(), b"B" * 32, proof.deadline
    )
    expected = {
        "refusal": SessionAuthorizationRequired,
        "before_commit": ResearchCostUnavailable,
        "commit": ResearchCostUncertain,
        "after_commit": ResearchCostUncertain,
    }[failure]
    with authorization_scope(replacement):
        with pytest.raises(expected):
            admission.dispatch(operation, "extraction")
        assert current_authorization() is replacement
    assert len(commits) == int(failure in {"commit", "after_commit"})
