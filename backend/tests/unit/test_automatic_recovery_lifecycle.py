"""Application ownership and post-commit recovery wakeups stay independent."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, cast
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.api import bff_application_resources as application
from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.research_reports.automatic_model_recovery import ResponseLookup
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.storage.postgresql.automatic_recovery import (
    PostgresqlRecoveryStore,
)
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
    ExecutionUnitOfWork,
)
from game_market_intel.storage.postgresql.model_followup_store import (
    PostgresqlFollowupStore,
)
from game_market_intel.storage.postgresql.model_queue import (
    PostgresqlModelQueue,
    QueueUnitOfWork,
)

if TYPE_CHECKING:
    from test_automatic_model_recovery import NOW, lease
    from test_bff_application_config import synthetic_configuration
    from test_bff_application_resources import ResourceProbe
    from test_model_queue import Harness
else:
    from tests.unit.test_automatic_model_recovery import NOW, lease
    from tests.unit.test_bff_application_config import synthetic_configuration
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_model_queue import Harness


@pytest.mark.parametrize(
    "features", [(), ("automatic_recovery",), ("automatic_recovery", "model_followup")]
)
def test_worker_is_owned_only_by_new_schema_and_closes_before_database(
    monkeypatch: pytest.MonkeyPatch, features: tuple[str, ...]
) -> None:
    probe = ResourceProbe(monkeypatch)
    config = load_bff_application_configuration(synthetic_configuration())
    assert config is not None
    factory = Mock()
    enabled = "automatic_recovery" in features
    factories = probe.factories()
    created: list[object] = []

    class Worker:
        def __init__(
            self,
            store: PostgresqlRecoveryStore,
            lookup_factory: Callable[[], tuple[ResponseLookup, Callable[[], None]]],
            *,
            clock: Callable[[], datetime],
            followups: PostgresqlFollowupStore | None,
        ) -> None:
            assert (followups is not None) == ("model_followup" in features)
            if followups is not None:
                assert followups.engine is probe.engines[0]
            assert store._engine is probe.engines[0]
            self.lookup_factory = lookup_factory
            created.append(self)
            probe.events.append("acquire:recovery")

        def close(self) -> None:
            assert not any(event.startswith("close:db") for event in probe.events)
            probe.events.append("close:recovery")

    monkeypatch.setattr(application, "AutomaticModelRecovery", Worker)

    factories = replace(factories, recovery_lookup=factory)
    resources = application.BffApplicationResources(config, factories)
    # Isolate worker ownership; exact profile admission has separate database proofs.
    monkeypatch.setattr(
        application,
        "application_capabilities",
        Mock(return_value=frozenset(features)),
    )

    async def run() -> None:
        async with resources.history():
            assert len(created) == int(enabled)
            factory.assert_not_called()

    asyncio.run(run())
    assert len(created) == int(enabled)
    assert probe.events.count("close:recovery") == int(enabled)
    assert probe.events.count("close:db0") == 1
    assert not resources._automatic_recovery_schema
    assert not resources._model_followup_schema
    factory.assert_not_called()


@pytest.mark.parametrize("action", ["register", "finish"])
@pytest.mark.parametrize("commit_fails", [False, True])
def test_execution_wakes_only_after_confirmed_commit_and_closed_transaction(
    action: str, commit_fails: bool
) -> None:
    opened = False
    notify = Mock()
    unit = Mock()
    unit.commit.side_effect = RuntimeError("unknown") if commit_fails else None

    @contextmanager
    def factory(owner: UUID) -> Iterator[Mock]:
        nonlocal opened
        assert owner == UUID(int=1)
        opened = True
        try:
            yield unit
        finally:
            opened = False

    def changed() -> None:
        assert not opened
        unit.commit.assert_called_once()
        notify()

    selected = lease()
    authorization = BusinessSessionAuthorization(
        UUID(int=1), UUID(int=2), b"a" * 32, NOW + timedelta(hours=1)
    )
    execution = BoundModelExecution(
        lambda owner: cast(ExecutionUnitOfWork, factory(owner)),
        "research",
        selected.binding.operation_id,
        UUID(int=1),
        authorization,
        on_change=changed,
    )

    def perform() -> None:
        if action == "register":
            execution.register(selected.binding)
        else:
            execution.finish()

    if commit_fails:
        with pytest.raises(ResearchCostUncertain):
            perform()
        notify.assert_not_called()
    else:
        perform()
        notify.assert_called_once()
    assert not opened


def test_queue_wakes_on_entry_and_cancellation_without_polling_wake_storm() -> None:
    fixture = Harness(["waiting", "waiting", "ready"])
    notifications: list[str] = []

    def changed() -> None:
        assert not fixture.open
        notifications.append(fixture.actions[-1])

    queue = PostgresqlModelQueue(
        lambda owner: cast(QueueUnitOfWork, fixture.factory(owner)),
        clock=lambda: fixture.now,
        wait=fixture.wait,
        on_change=changed,
    )
    queue.acquire(UUID(int=1), "research", UUID(int=2))
    queue.cancel(UUID(int=1), "research", UUID(int=2))
    assert fixture.actions == ["enter", "claim", "claim", "cancel"]
    assert notifications == ["enter", "cancel"]
