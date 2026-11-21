"""Synthetic saved-extension ownership, exact inputs and cancellation fences."""

from __future__ import annotations

import asyncio
import hashlib
import threading
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest
from fastapi import Request
from starlette.responses import Response

from game_market_intel.api import bff_competition_extension as route
from game_market_intel.api.bff_http_common import RejectedRequest
from game_market_intel.api.bff_product_runtime import BffProductRuntime
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_strategy import (
    ExecuteStrategy,
    read_body,
    strategy_request,
)
from game_market_intel.api.bff_strategy_runtime import BffStrategyRuntime
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.authentication.current_session import (
    CurrentSessionResolution,
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
)
from game_market_intel.research_reports.competition_bundle import CandidateDecision
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.model_dispatch_scope import (
    mark_model_dispatched,
)
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    current_product_execution,
)
from game_market_intel.research_reports.strategy_inputs import StrategyRequest
from game_market_intel.services.owned_competition_product import OwnedCompetitionProduct
from game_market_intel.services.owned_strategy import OwnedStrategyService, StrategyView
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from game_market_intel.storage.postgresql.daily_product import DailyProductNotConfigured

if TYPE_CHECKING:
    from test_owned_competition_product import ProductOwner
else:
    from tests.unit.test_owned_competition_product import ProductOwner


class Extension:
    def __init__(self) -> None:
        self.db = ProductOwner()
        self.report = self.db.current.report_id
        self.owner = self.db.product.owner_user_id
        self.original = self.db.originals[self.report]
        self.context = SafeAuthenticatedSessionContext(
            self.owner,
            "user",
            self.db.proof.session,
            self.db.clock - timedelta(minutes=1),
            self.db.clock,
            self.db.proof.admission_deadline,
            self.db.proof.deadline,
            self.db.proof.credential_digest,
            self.db.proof.policy_version,
        )
        self.runtime = Mock(spec=BffReportHistoryRuntime)
        self.guard, self.session = Mock(), Mock()
        self.guard.authorize.return_value = SessionMutationAuthorizationResult(
            "authorized", "retain_cookie", self.context
        )
        self.session.resolve.return_value = CurrentSessionResolution(
            "authenticated", "retain_cookie", self.context
        )
        self.runtime.authentication = SimpleNamespace(
            session=SimpleNamespace(
                mutation_guard=self.guard, current_session=self.session
            )
        )
        self.requests, self.completion = Mock(), Mock()
        self.start = self.db.start
        self.requests.begin_extension.side_effect = self.begin
        self.requests.close_unfinished.side_effect = self.close
        self.runtime.products = BffProductRuntime(self.requests, self.completion)
        self.legacy = Mock(spec=OwnedStrategyService)
        self.legacy.read.return_value = StrategyView(self.original, None, None, None)
        self.legacy.execute.return_value = self.legacy.read.return_value
        self.legacy.available_plan.return_value = self.start.strategy_plan
        self.competition = Mock(spec=OwnedCompetitionProduct)
        self.competition.execute = AsyncMock(side_effect=self.execute)
        self.runtime.strategy = BffStrategyRuntime(
            self.legacy, Mock(), self.competition
        )
        self.runtime.pdf_clock.return_value = self.db.clock
        self.execution = ExecuteStrategy(request=self.db.request)
        self.cancelled = threading.Event()
        self.events: list[str] = []

    def begin(self, context: ProductExecutionContext, *_: object) -> object:
        assert current_authorization() == self.db.proof
        self.events.append("begin")
        attempt = self.start.attempt.model_copy(
            update={
                "attempt_id": context.attempt_id,
                "request_sha256": context.request_sha256,
            }
        )
        self.start = replace(self.start, attempt=attempt)
        return self.start

    def close(self, context: ProductExecutionContext) -> object:
        assert current_product_execution(self.owner) == context
        assert current_authorization() == self.db.proof
        self.events.append("close")
        return self.start.attempt.fail_after_fencing(self.db.clock)

    async def execute(self, *args: Any, **kwargs: Any) -> object:
        assert current_authorization() == self.db.proof
        assert current_product_execution(self.owner) == self.start.context
        self.events.append("execute")
        assert kwargs["prior"] == self.execution.prior_attempt
        return SimpleNamespace(
            model_receipt=SimpleNamespace(
                state="completed", plan=self.start.strategy_plan
            )
        )

    async def run(self) -> Response:
        return await route.execute_strategy_product(
            self.runtime,
            Mock(),
            self.report,
            self.execution,
            self.cancelled,
            self.start.attempt.attempt_id,
        )


@pytest.mark.parametrize("explicit", [False, True])
def test_exact_b_inputs_scope_and_one_completion(explicit: bool) -> None:
    async def run() -> None:
        f = Extension()
        if not explicit:
            raw = f.db.request.model_dump(
                exclude={"version", "maximum_comparisons", "choices"}
            )
            f.execution = ExecuteStrategy(request=StrategyRequest.model_validate(raw))
        result = await f.run()
        assert result.status_code == 200
        args = f.competition.execute.call_args.args
        assert isinstance(args[2], CompetitionRequest)
        assert args[2] == f.db.request
        f.runtime.reports.read.assert_not_called()
        f.legacy.execute.assert_not_called()
        f.completion.finish.assert_called_once_with(f.start.context, None)
        assert f.events == ["begin", "execute", "close"]
        assert result.headers["X-GML-Product-Request"] == str(
            f.start.attempt.attempt_id
        )
        assert current_product_execution(f.owner) is None
        assert current_authorization() is None

    asyncio.run(run())


@pytest.mark.parametrize("change", ["none", "owner", "session", "credential", "expiry"])
@pytest.mark.parametrize("replay", [False, True])
def test_release_rechecks_identity_even_for_replays(change: str, replay: bool) -> None:
    async def run() -> None:
        f = Extension()
        f.start = replace(f.start, replayed=replay)
        updates: dict[str, Any] = {
            "owner": {"user_id": UUID(int=9001)},
            "session": {"session_id": UUID(int=9002)},
            "credential": {"credential_digest": b"y" * 32},
            "expiry": {
                "absolute_expires_at": f.context.absolute_expires_at
                + timedelta(seconds=1)
            },
            "none": {},
        }
        final = replace(f.context, **updates[change])
        f.guard.authorize.side_effect = [
            SessionMutationAuthorizationResult(
                "authorized", "retain_cookie", f.context
            ),
            SessionMutationAuthorizationResult("authorized", "retain_cookie", final),
        ]
        result = await f.run()
        assert result.status_code == (
            401 if change != "none" else 202 if replay else 200
        )
        if replay:
            f.competition.execute.assert_not_called()
            f.completion.finish.assert_not_called()
            f.requests.close_unfinished.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize(
    "fault",
    [
        "missing_owner",
        "no_b_plan",
        "changed_original",
        "wrong_target",
        "stale_prior",
        "active_prior",
        "unknown_fee",
        "finish",
    ],
)
def test_refusal_never_downgrades_or_retries(fault: str) -> None:
    async def run() -> None:
        f = Extension()
        if fault == "missing_owner":
            f.runtime.strategy = BffStrategyRuntime(f.legacy, Mock())
        elif fault == "no_b_plan":
            f.start = replace(f.start, competition_authority=None)
        elif fault == "changed_original":
            f.legacy.read.side_effect = [
                StrategyView(f.original, None, None, None),
                StrategyView(b"changed", None, None, None),
            ]
        elif fault == "wrong_target":
            selection = f.execution.request.selections[0].model_copy(
                update={"report_id": "report-000000000009"}
            )
            f.execution = ExecuteStrategy(
                request=f.db.request.model_copy(update={"selections": (selection,)})
            )
        elif fault == "stale_prior":
            f.execution = f.execution.model_copy(update={"prior_attempt": UUID(int=90)})
        elif fault == "active_prior":
            prior = Mock(run_id=UUID(int=90), state="reserved")
            f.legacy.read.return_value = StrategyView(f.original, None, None, prior)
            f.execution = f.execution.model_copy(update={"prior_attempt": prior.run_id})
        elif fault == "unknown_fee":
            f.competition.execute.side_effect = ResearchCostUncertain()
        else:
            f.completion.finish.side_effect = RuntimeError(
                "synthetic completion failure"
            )
        result = await f.run()
        assert result.status_code == 503
        f.legacy.execute.assert_not_called()
        f.requests.close_unfinished.assert_called_once()
        if fault not in {"unknown_fee", "finish"}:
            f.competition.execute.assert_not_called()
        else:
            assert f.competition.execute.await_count == 1
        if fault != "finish":
            f.completion.finish.assert_not_called()

    asyncio.run(run())


def test_a_catalog_preserves_legacy_owner_and_hash() -> None:
    async def run() -> None:
        f = Extension()
        f.start = replace(f.start, competition_authority=None)
        raw = f.db.request.model_dump(
            exclude={"version", "maximum_comparisons", "choices"}
        )
        f.execution = ExecuteStrategy(request=StrategyRequest.model_validate(raw))
        result = await f.run()
        assert result.status_code == 200
        f.competition.execute.assert_not_called()
        plan = f.start.strategy_plan
        assert plan is not None
        assert f.legacy.execute.call_args.kwargs["expected_plan_sha256"] == plan.sha256
        f.completion.finish.assert_called_once()

    asyncio.run(run())


@pytest.mark.parametrize("fault", ["owner", "quota", "custody"])
def test_admission_and_release_failures_do_not_expose_saved_result(fault: str) -> None:
    async def run() -> None:
        f = Extension()
        if fault == "owner":
            f.legacy.read.side_effect = PersistenceNotFoundError()
        elif fault == "quota":
            f.requests.begin_extension.side_effect = DailyProductNotConfigured()
        else:
            f.legacy.read.side_effect = [
                f.legacy.read.return_value,
                f.legacy.read.return_value,
                PersistenceNotFoundError(),
            ]
        result = await f.run()
        assert result.status_code == (503 if fault == "quota" else 404)
        f.completion.finish.assert_not_called()
        if fault in {"owner", "quota"}:
            f.requests.close_unfinished.assert_not_called()
            f.competition.execute.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("stage", ["begin", "finish", "close"])
def test_repeated_cancel_keeps_committed_admission_and_drains_close(stage: str) -> None:
    async def run() -> None:
        f = Extension()
        entered, release = threading.Event(), threading.Event()
        target = {
            "begin": f.requests.begin_extension,
            "finish": f.completion.finish,
            "close": f.requests.close_unfinished,
        }[stage]
        original = target.side_effect

        def pause(*args: Any) -> object:
            entered.set()
            assert release.wait(5), "Synthetic test failed to release its worker."
            return original(*args) if original is not None else None

        target.side_effect = pause
        task = asyncio.create_task(f.run())
        try:
            async with asyncio.timeout(5):
                while not entered.is_set():
                    await asyncio.sleep(0.005)
            task.cancel()
            await asyncio.sleep(0)
            task.cancel()
            await asyncio.sleep(0)
            assert not task.done()
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        f.requests.close_unfinished.assert_called_once()
        if stage == "begin":
            f.competition.execute.assert_not_called()
            f.completion.finish.assert_not_called()
        assert current_product_execution(f.owner) is None
        assert current_authorization() is None

    asyncio.run(run())


@pytest.mark.parametrize(
    "raw",
    [
        b'{"request":{},"request":{}}',
        b'{"request":{"version":"unknown"}}',
        b"x" * 16385,
    ],
)
def test_bounded_closed_body_rejects_invalid_input(raw: bytes) -> None:
    async def run() -> None:
        async def receive() -> dict[str, object]:
            return {"type": "http.request", "body": raw, "more_body": False}

        with pytest.raises(RejectedRequest):
            await read_body(Request({"type": "http"}, receive), len(raw))

    asyncio.run(run())


def test_body_keeps_legacy_hash_and_explicit_competition_choices() -> None:
    async def run() -> None:
        f = Extension()
        for request in (
            f.db.request.model_copy(
                update={
                    "choices": (
                        CandidateDecision(
                            igdb_id=93, role=None, reason="Excluded synthetic choice."
                        ),
                    )
                }
            ),
            StrategyRequest.model_validate(
                f.db.request.model_dump(
                    exclude={"version", "maximum_comparisons", "choices"}
                )
            ),
        ):
            raw = ExecuteStrategy(request=request).model_dump_json().encode()

            async def receive() -> dict[str, object]:
                return {"type": "http.request", "body": raw, "more_body": False}

            value = await read_body(Request({"type": "http"}, receive), len(raw))
            assert type(value.request) is type(request)
            assert value.request == request
            assert (
                hashlib.sha256(value.model_dump_json().encode()).digest()
                == hashlib.sha256(raw).digest()
            )

    asyncio.run(run())


@pytest.mark.parametrize("paid", [False, True])
def test_http_disconnect_fences_only_undispatched_work(
    paid: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def run() -> None:
        f = Extension()
        entered, observed = asyncio.Event(), asyncio.Event()
        raw = f.execution.model_dump_json().encode()

        class Disconnected(Request):
            async def is_disconnected(self) -> bool:
                await entered.wait()
                observed.set()
                return True

        async def receive() -> dict[str, object]:
            return {"type": "http.request", "body": raw, "more_body": False}

        async def operation(*args: Any) -> Response:
            stop = args[4]
            if paid:
                mark_model_dispatched()
            entered.set()
            await observed.wait()
            assert stop.is_set() is not paid
            return Response(status_code=200 if paid else 503)

        monkeypatch.setattr(route, "execute_strategy_product", operation)
        request = Disconnected(
            {
                "type": "http",
                "headers": [
                    (b"idempotency-key", str(f.start.attempt.attempt_id).encode())
                ],
            },
            receive,
        )
        result = await strategy_request(
            request, f.runtime, Mock(), f.report, len(raw), execute=True
        )
        assert result.status_code == (200 if paid else 503)

    asyncio.run(run())


def test_http_shutdown_repeated_cancel_drains_owned_operation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        f = Extension()
        entered, release, closed = asyncio.Event(), asyncio.Event(), asyncio.Event()
        raw = f.execution.model_dump_json().encode()
        request = Mock(spec=Request)
        request.scope = {
            "headers": [(b"idempotency-key", str(f.start.attempt.attempt_id).encode())]
        }
        request.is_disconnected = AsyncMock(return_value=False)

        async def stream() -> Any:
            yield raw

        request.stream = stream

        async def operation(*args: Any) -> Response:
            entered.set()
            await release.wait()
            assert args[4].is_set()
            closed.set()
            return Response(status_code=503)

        monkeypatch.setattr(route, "execute_strategy_product", operation)
        task = asyncio.create_task(
            strategy_request(
                request, f.runtime, Mock(), f.report, len(raw), execute=True
            )
        )
        await entered.wait()
        task.cancel()
        await asyncio.sleep(0)
        task.cancel()
        await asyncio.sleep(0)
        assert not task.done() and not closed.is_set()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert closed.is_set()

    asyncio.run(run())
