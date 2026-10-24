"""Worker, cancellation and transaction boundaries; SQL doubles, no live database."""

from __future__ import annotations

import asyncio
import json
import threading
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Literal, cast
from unittest.mock import Mock
from uuid import UUID

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import completing_only
from game_market_intel.research_reports.collection_receipt import (
    CollectionObservation,
    CollectionState,
)
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.competition_receipt import collection_unresolved
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.services.competition_accounting import (
    CompetitionCollectionAccounting,
)
from game_market_intel.services.owned_strategy import StrategyUnitOfWork
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository

if TYPE_CHECKING:
    from test_competition_collection_run import receipt
    from test_strategy_core import NOW
else:
    from tests.unit.test_competition_collection_run import receipt
    from tests.unit.test_strategy_core import NOW


OBSERVATION = CollectionObservation(
    status_code=200, received_bytes=0, body_complete=True, elapsed_ms=1
)


class Transactions:
    """Fake durable state changes only on commit; not a SQL acceptance claim."""

    def __init__(self) -> None:
        self.current = receipt()
        self.proof = BusinessSessionAuthorization(
            self.current.owner_user_id,
            UUID(int=902),
            b"x" * 32,
            NOW + timedelta(hours=1),
        )
        self.operation = ResearchCostOperation(
            self.current.run_id,
            self.current.owner_user_id,
            self.current.plan.model_plan.cost,
            authorization=self.proof,
        )
        self.pending = self.current
        self.open = False
        self.allowed = True
        self.fail_commit = False
        self.before_commit: Callable[[], None] = lambda: None
        self.actions: list[tuple[str, bool, int]] = []
        self.commits = 0
        self.rollbacks = 0
        self.daily_products = Mock()
        self.strategy = Mock(spec=PostgresqlStrategyRepository)
        self.strategy.collection_command.side_effect = self.command

    def factory(self, owner: UUID) -> StrategyUnitOfWork:
        assert owner == self.current.owner_user_id
        assert current_authorization() == self.proof
        return cast(StrategyUnitOfWork, self)

    def __enter__(self) -> Transactions:
        assert not self.open
        self.open = True
        self.pending = self.current
        return self

    def __exit__(self, *args: object) -> Literal[False]:
        self.open = False
        return False

    def commit(self) -> None:
        assert self.open
        self.before_commit()
        self.current = self.pending
        self.commits += 1
        if self.fail_commit:
            raise RuntimeError("Synthetic unknown commit acknowledgement.")

    def rollback(self) -> None:
        assert self.open
        self.rollbacks += 1

    def command(
        self, report: str, run: UUID, action: str, **kwargs: Any
    ) -> CompetitionCollectionRun:
        assert self.open
        assert (report, run) == (self.current.report_id, self.current.run_id)
        assert kwargs["plan"] == self.current.plan
        assert kwargs["binding"] == self.current.binding_sha256
        self.actions.append((action, completing_only(), threading.get_ident()))
        if action in {"release_unused", "fail", "expire"}:
            released = tuple(
                row.advance("released") if row.state == "reserved" else row
                for row in self.current.collection_receipts
            )
            value = self.current.model_dump(mode="json")
            value["collection_receipts"] = [
                row.model_dump(mode="json") for row in released
            ]
            if action in {"fail", "expire"}:
                value.update(
                    state="uncertain" if collection_unresolved(released) else "failed",
                    closed_at=(
                        self.current.closed_at or self.current.updated_at
                    ).isoformat(),
                )
            self.pending = CompetitionCollectionRun.model_validate_json(
                json.dumps(value)
            )
        elif action != "inspect":
            call = kwargs["call"]
            states: dict[str, CollectionState] = {
                "source_dispatch": "dispatched",
                "source_return": "returned",
                "source_settle": "settled",
                "source_release": "released",
                "source_timeout": "transport_timeout",
                "source_failure": "transport_failure",
            }
            state = states[action]
            rows = tuple(
                row.advance(state, observation=kwargs["observation"])
                if row.call == call
                else row
                for row in self.current.collection_receipts
            )
            payload = self.current.model_dump(mode="json")
            payload.update(
                collection_receipts=[row.model_dump(mode="json") for row in rows],
            )
            self.pending = CompetitionCollectionRun.model_validate_json(
                json.dumps(payload)
            )
        return self.pending

    def check(self) -> None:
        if not self.allowed:
            raise ResearchCostUnavailable()

    def adapter(self) -> CompetitionCollectionAccounting:
        return CompetitionCollectionAccounting(
            self.factory,
            BffWorkerExecutor(),
            self.current.report_id,
            self.current.binding_sha256,
            self.current.plan,
            self.operation,
            check=self.check,
        )


def test_each_receipt_uses_a_closed_worker_transaction() -> None:
    async def run() -> None:
        db = Transactions()
        accounting = db.adapter()
        call = db.current.plan.calls[-1]
        loop_thread = threading.get_ident()
        for state, observation in (
            ("dispatched", None),
            ("returned", OBSERVATION),
            ("settled", None),
        ):
            await accounting.transition(call, cast(CollectionState, state), observation)
            assert not db.open
        await accounting.release_reserved()
        await accounting.require_known()
        assert all(thread != loop_thread for _, _, thread in db.actions)
        assert [action[:2] for action in db.actions[:3]] == [
            ("source_dispatch", False),
            ("source_return", True),
            ("source_settle", True),
        ]
        assert db.current.collection_receipts[-1].spent_usd_nano == 0
        assert all(
            row.state == "released" and row.spent_usd_nano is None
            for row in db.current.collection_receipts[:-1]
        )
        db.strategy.command.assert_not_called()
        assert db.current.state == "collecting"
        assert db.current.closed_at is None
        assert db.current.bundle_sha256 is None
        assert db.commits == 4
        assert db.rollbacks == 1
        assert [action[:2] for action in db.actions[-3:]] == [
            ("inspect", True),
            ("release_unused", True),
            ("inspect", True),
        ]
        assert current_authorization() is None and not completing_only()

    asyncio.run(run())


@pytest.mark.parametrize("bulk", [False, True])
def test_cancellation_drains_the_committing_worker_without_provider_dispatch(
    bulk: bool,
) -> None:
    async def run() -> None:
        db = Transactions()
        accounting = db.adapter()
        loop = asyncio.get_running_loop()
        entered = asyncio.Event()
        release = threading.Event()
        provider_calls: list[str] = []

        def hold() -> None:
            loop.call_soon_threadsafe(entered.set)
            assert release.wait(5), "Test did not release its owned worker."

        db.before_commit = hold

        async def dispatch() -> None:
            if bulk:
                await accounting.release_reserved()
            else:
                await accounting.transition(db.current.plan.calls[-1], "dispatched")
            provider_calls.append("history")

        task = asyncio.create_task(dispatch())
        try:
            await asyncio.wait_for(entered.wait(), 5)
            task.cancel()
            await asyncio.sleep(0)
            assert db.open and not task.done()
            task.cancel()
            await asyncio.sleep(0)
            assert db.open and not task.done()
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert not db.open and db.commits == 1
        assert provider_calls == []
        if bulk:
            assert all(
                row.state == "released" for row in db.current.collection_receipts
            )
            assert all(
                row.spent_usd_nano is None for row in db.current.collection_receipts
            )
            assert [action[0] for action in db.actions] == ["inspect", "release_unused"]
            db.strategy.command.assert_not_called()
        else:
            assert db.current.collection_receipts[-1].state == "dispatched"
            assert db.current.collection_receipts[-1].spent_usd_nano is None
            with pytest.raises(ResearchCostUncertain):
                await accounting.require_known()
            assert sum(action == "source_dispatch" for action, _, _ in db.actions) == 1

    asyncio.run(run())


def test_unknown_commit_is_not_replayed_or_released() -> None:
    async def run() -> None:
        db = Transactions()
        accounting = db.adapter()
        db.fail_commit = True
        with pytest.raises(ResearchCostUncertain):
            await accounting.transition(db.current.plan.calls[-1], "dispatched")
        assert not db.open and db.commits == 1
        db.fail_commit = False
        await accounting.release_reserved()
        with pytest.raises(ResearchCostUncertain):
            await accounting.require_known()
        row = db.current.collection_receipts[-1]
        assert row.state == "dispatched" and row.spent_usd_nano is None
        assert db.current.bundle_sha256 is None
        db.strategy.command.assert_not_called()

    asyncio.run(run())


def test_stopping_blocks_collection_but_permits_recording_and_cleanup() -> None:
    async def run() -> None:
        db = Transactions()
        accounting = db.adapter()
        token, validate, _, revoke, _ = db.current.plan.calls

        def stop() -> None:
            db.allowed = False

        db.before_commit = stop
        with pytest.raises(ResearchCostUnavailable):
            await accounting.transition(token, "dispatched")
        assert db.current.collection_receipts[0].state == "dispatched"
        db.before_commit = lambda: None
        before = len(db.actions)
        with pytest.raises(ResearchCostUnavailable):
            await accounting.transition(validate, "dispatched")
        assert len(db.actions) == before
        await accounting.transition(token, "returned", OBSERVATION)
        await accounting.transition(token, "settled")
        with pytest.raises(ResearchCostUncertain):
            await accounting.require_known()
        await accounting.transition(revoke, "dispatched")
        assert db.actions[-1][1]  # Cleanup has completion scope, not new work.
        await accounting.transition(revoke, "returned", OBSERVATION)
        await accounting.transition(revoke, "settled")
        await accounting.release_reserved()
        await accounting.require_known()
        assert not db.open and db.current.state == "collecting"
        db.strategy.command.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize(
    "mutation", ["owner", "policy", "missing_proof", "proof_owner"]
)
def test_adapter_rejects_mismatched_parent_before_sql(mutation: str) -> None:
    db = Transactions()
    if mutation == "owner":
        db.operation = replace(db.operation, owner=UUID(int=908))
    elif mutation == "policy":
        db.operation = replace(
            db.operation,
            policy=db.operation.policy.model_copy(update={"input_rate": 3}),
        )
    elif mutation == "missing_proof":
        db.operation = replace(db.operation, authorization=None)
    else:
        db.operation = replace(
            db.operation, authorization=replace(db.proof, owner=UUID(int=908))
        )
    with pytest.raises(ResearchCostUnavailable):
        db.adapter()
    assert db.actions == [] and db.commits == 0


@pytest.mark.parametrize(
    "mutation", ["call", "reserved", "missing_observation", "extra"]
)
def test_invalid_transition_never_enters_database(mutation: str) -> None:
    async def run() -> None:
        db = Transactions()
        call = db.current.plan.calls[-1]
        state: CollectionState = "dispatched"
        observation = None
        if mutation == "call":
            call = call.model_copy(update={"request_sha256": "b" * 64})
        elif mutation == "reserved":
            state = "reserved"
        elif mutation == "missing_observation":
            state = "returned"
        else:
            observation = OBSERVATION
        with pytest.raises(ResearchCostUnavailable):
            await db.adapter().transition(call, state, observation)
        assert db.actions == [] and db.commits == 0

    asyncio.run(run())


@pytest.mark.parametrize("unknown", [False, True])
def test_close_survives_stopping_and_replays_without_refunding(unknown: bool) -> None:
    async def run() -> None:
        db = Transactions()
        accounting = db.adapter()
        if unknown:
            await accounting.transition(db.current.plan.calls[-1], "dispatched")
        db.allowed = False
        result = await accounting.close()
        assert result.state == ("uncertain" if unknown else "failed")
        assert result.closed_at is not None and result.bundle_sha256 is None
        assert all(row.spent_usd_nano is None for row in result.collection_receipts)
        assert await accounting.close() == result
        assert all(completing for _, completing, _ in db.actions[-4:])
        db.strategy.command.assert_not_called()

    asyncio.run(run())


def test_unknown_close_acknowledgement_requires_exact_readback() -> None:
    async def run() -> None:
        db = Transactions()
        accounting = db.adapter()
        db.fail_commit = True
        with pytest.raises(ResearchCostUncertain):
            await accounting.close()
        assert db.commits == 1 and db.current.state == "failed"
        prior = db.current
        db.fail_commit = False
        assert await accounting.close() == prior
        assert db.commits == 2 and not db.open

    asyncio.run(run())


def test_close_cancellation_drains_its_owned_transaction() -> None:
    async def run() -> None:
        db = Transactions()
        loop = asyncio.get_running_loop()
        entered = asyncio.Event()
        release = threading.Event()

        def hold() -> None:
            loop.call_soon_threadsafe(entered.set)
            assert release.wait(5)

        db.before_commit = hold
        task = asyncio.create_task(db.adapter().close())
        try:
            await asyncio.wait_for(entered.wait(), 5)
            task.cancel()
            await asyncio.sleep(0)
            assert db.open and not task.done()
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert not db.open and db.commits == 1 and db.current.state == "failed"
        db.strategy.command.assert_not_called()

    asyncio.run(run())


def repository(result: object) -> tuple[PostgresqlStrategyRepository, Mock]:
    session = Mock(spec=Session)
    session.execute.return_value.scalar_one.return_value = result
    repo = PostgresqlStrategyRepository(
        cast(Session, session), receipt().owner_user_id, lambda: None
    )
    return repo, session


@pytest.mark.parametrize(
    "mutation", ["run", "owner", "report", "binding", "plan", "absent", "A"]
)
def test_collection_repository_rejects_wrong_saved_identity(mutation: str) -> None:
    original = receipt()
    value = original.model_dump(mode="json")
    if mutation == "run":
        value["run_id"] = str(UUID(int=912))
    elif mutation == "owner":
        value["owner_user_id"] = str(UUID(int=981))
    elif mutation == "report":
        value["report_id"] = "report-999999999999"
    elif mutation == "binding":
        value["binding_sha256"] = "b" * 64
    elif mutation == "plan":
        value["plan"]["collection_authorization_reference"] = "different-authority"
    elif mutation == "absent":
        value = {"outcome": "absent"}
    else:
        value["plan"] = value["plan"]["model_plan"]
        del value["collection_receipts"]
    repo, _ = repository(value)
    with pytest.raises((ResearchCostUnavailable, ValidationError)):
        repo.collection_command(
            original.report_id,
            original.run_id,
            "inspect",
            binding=original.binding_sha256,
            plan=original.plan,
        )


def test_collection_repository_sends_only_metadata_and_exact_bound_call() -> None:
    original = receipt()
    repo, session = repository(original.model_dump(mode="json"))
    result = repo.collection_command(
        original.report_id,
        original.run_id,
        "source_return",
        binding=original.binding_sha256,
        plan=original.plan,
        call=original.plan.calls[-1],
        observation=OBSERVATION,
    )
    assert result == original
    query, params = session.execute.call_args.args
    assert "gmi.competition_collection_command" in str(query)
    assert "gmi.strategy_command" not in str(query)
    assert params["owner"] == original.owner_user_id
    assert params["run"] == original.run_id
    assert params["stage"] == "history-0"
    assert json.loads(params["payload"]) == OBSERVATION.model_dump(mode="json")
    assert json.loads(params["plan"]) == original.plan.model_dump(mode="json")


def test_authentication_refusal_is_not_converted_to_empty_collection() -> None:
    original = receipt()
    repo, _ = repository({"outcome": "authentication_required"})
    with pytest.raises(SessionAuthorizationRequired):
        repo.collection_command(
            original.report_id,
            original.run_id,
            "inspect",
            binding=original.binding_sha256,
            plan=original.plan,
        )
