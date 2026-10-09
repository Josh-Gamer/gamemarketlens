"""Queue waiting is bounded, cancellable and does not retain database work."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from typing import cast
from uuid import UUID, uuid4

import pytest

from game_market_intel.api.bff_direct_research_http import _service_failure
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_queue import (
    ModelQueueUnavailable,
    QueueReason,
)
from game_market_intel.storage.postgresql.model_queue import (
    PostgresqlModelQueue,
    QueueUnitOfWork,
)


class Harness:
    def __init__(self, results: list[str]) -> None:
        self.results = iter(results)
        self.actions: list[str] = []
        self.now = 0.0
        self.open = False
        self.locked = False
        self.commits = 0
        self.fail_commit = False

    @contextmanager
    def factory(self, owner: UUID) -> Iterator[Harness]:
        assert not self.open
        self.open = True
        self.locked = False
        try:
            yield self
        finally:
            self.open = False

    @property
    def model_queue(self) -> Harness:
        return self

    @property
    def daily_products(self) -> Harness:
        return self

    def lock_execution(self, *, required: bool) -> None:
        assert self.open and not required
        self.locked = True

    def command(self, kind: str, operation: UUID, action: str) -> str:
        assert self.open and self.locked
        self.actions.append(action)
        return "cancelled" if action == "cancel" else next(self.results)

    def commit(self) -> None:
        assert self.open
        self.commits += 1
        if self.fail_commit:
            raise RuntimeError("Commit outcome unknown")

    def wait(self, seconds: float) -> None:
        assert not self.open
        self.now += seconds

    def queue(self) -> PostgresqlModelQueue:
        return PostgresqlModelQueue(
            lambda owner: cast(QueueUnitOfWork, self.factory(owner)),
            clock=lambda: self.now,
            wait=self.wait,
        )


def test_waiting_releases_connection_and_claims_without_new_submission() -> None:
    fixture = Harness(["waiting", "waiting", "ready"])
    fixture.queue().acquire(uuid4(), "research", uuid4())
    assert fixture.actions == ["enter", "claim", "claim"]
    assert fixture.commits == 3 and fixture.now == 4 and not fixture.open


def test_local_deadline_cancels_without_replaying_enter() -> None:
    fixture = Harness(["waiting"] * 166)
    with pytest.raises(ModelQueueUnavailable) as caught:
        fixture.queue().acquire(uuid4(), "research", uuid4())
    assert caught.value.reason == "queue_expired"
    assert fixture.now == 330 and fixture.actions.count("enter") == 1
    assert fixture.actions[-1] == "cancel" and not fixture.open


def test_duplicate_does_not_cancel_an_existing_operation() -> None:
    fixture = Harness(["queue_duplicate"])
    with pytest.raises(ModelQueueUnavailable):
        fixture.queue().acquire(uuid4(), "research", uuid4())
    assert fixture.actions == ["enter"]


def test_unknown_commit_is_never_retried_or_dispatched() -> None:
    fixture = Harness(["ready"])
    fixture.fail_commit = True
    with pytest.raises(RuntimeError, match="Commit outcome unknown"):
        fixture.queue().acquire(uuid4(), "research", uuid4())
    assert fixture.actions == ["enter", "cancel"] and not fixture.open


@pytest.mark.parametrize("cancel_at", [0, 2])
def test_cancellation_never_returns_a_permit(cancel_at: int) -> None:
    fixture = Harness(["waiting", "ready"])
    with pytest.raises(ModelQueueUnavailable):
        fixture.queue().acquire(
            uuid4(),
            "translation",
            uuid4(),
            cancelled=lambda: fixture.now >= cancel_at,
        )
    assert fixture.actions[-1] == "cancel" and not fixture.open
    assert fixture.actions.count("claim") == 0


@pytest.mark.parametrize(
    "result,exception",
    [
        ("authentication_required", SessionAuthorizationRequired),
        ("owner_risk_pending", ResearchCostUnavailable),
        ("risk_capacity", ResearchCostUnavailable),
        ("owner_risk_cooldown", ResearchCostUnavailable),
        ("owner_risk_rate_limit", ResearchCostUnavailable),
        ("risk_cooldown", ResearchCostUnavailable),
        ("risk_budget", ResearchCostUnavailable),
        ("disabled", ResearchCostUnavailable),
        ("private server detail", ResearchCostUnavailable),
    ],
)
def test_closed_errors_and_revocation_stop_waiting(
    result: str, exception: type[Exception]
) -> None:
    fixture = Harness([result])
    with pytest.raises(exception) as caught:
        fixture.queue().acquire(uuid4(), "strategy", uuid4())
    assert "private server detail" not in str(caught.value)
    assert fixture.actions == ["enter", "cancel"]


@pytest.mark.parametrize("reason", ["queue_full", "queue_duplicate", "queue_expired"])
def test_queue_http_reply_distinguishes_waiting_from_dispatched(
    reason: QueueReason,
) -> None:
    response = _service_failure(ModelQueueUnavailable(reason), operation="available")
    assert response.status_code == 409
    body = json.loads(bytes(response.body))
    assert body["errors"][0]["code"] == "research_" + reason
    assert body["data"] is None and body["warnings"] == []
