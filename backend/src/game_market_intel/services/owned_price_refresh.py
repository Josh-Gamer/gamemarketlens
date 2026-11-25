"""Select, dispatch and reopen a library price update under its original session."""

from __future__ import annotations

import asyncio
import hashlib
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Protocol
from uuid import UUID, uuid4

from game_market_intel.research_reports.market_refresh import (
    PriceRefreshRecord,
    PriceRefreshScope,
    derive_price_view,
)
from game_market_intel.services.market_comparison import MarketVersionUnavailable
from game_market_intel.services.owned_strategy import OwnedStrategyService
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_budgets import SOURCE_WAIT_SECONDS
from game_market_intel.source_scheduling import SourceWork
from game_market_intel.sources.itad_history import ItadHistorySource
from game_market_intel.sources.itad_history_contract import (
    HISTORY_SECONDS,
    HistoryRequest,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

_LOG = logging.getLogger(__name__)


class RefreshExecutor(Protocol):
    async def run[T](self, operation: Callable[[], T]) -> T: ...


class OwnedPriceRefresh:
    def __init__(
        self,
        factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork],
        strategy: OwnedStrategyService,
        gate: SourceAcquisitionGate,
        executor: RefreshExecutor,
        source: Callable[
            [Callable[[HistoryRequest], Awaitable[None]]], ItadHistorySource
        ],
        *,
        loop: asyncio.AbstractEventLoop,
        clock: Callable[[], datetime],
        expiry_changed: Callable[[], None],
        library_enabled: bool = False,
    ) -> None:
        self._factory, self._strategy, self._gate = factory, strategy, gate
        self._executor, self._source = executor, source
        self._loop, self._clock, self._expiry_changed = loop, clock, expiry_changed
        self._tasks: dict[tuple[UUID, UUID], asyncio.Task[None]] = {}
        self._closed = False
        self._library_enabled = library_enabled

    def select(
        self,
        owner: UUID,
        report: str,
        scope: PriceRefreshScope,
        *,
        start: bool,
        check: Callable[[], None],
        library: bool = False,
        operation: UUID | None = None,
    ) -> dict[str, object]:
        reply: dict[str, object] = {}
        with self._factory(owner) as uow:
            if self._library_enabled and library:
                listing = uow.price_refresh.library(
                    report,
                    scope,
                    "request" if start else "status" if operation is None else "open",
                    operation,
                )
                reply = listing.model_dump(mode="json", exclude={"refresh"})
                selection = listing.refresh
            elif operation is not None:
                raise MarketVersionUnavailable()
            else:
                selection = uow.price_refresh.select(report, scope, start)
            if start:
                uow.commit()
            else:
                uow.rollback()
        check()
        if selection is None:
            if operation is not None and not start:
                raise MarketVersionUnavailable()
            return {**reply, "refresh": None}
        if start and selection.state == "waiting":
            self._expiry_changed()
        op = selection.operation
        result: dict[str, object] = selection.model_dump(mode="json")
        if selection.state == "saved":
            row = self._read(owner, op)
            digest, reading = self._derive(owner, report, row)
            check()
            if (
                digest != selection.version
                or digest != row.result_hash
                or self._read(owner, op) != row
            ):
                raise MarketVersionUnavailable()
            result["reading"] = {"report_id": report, **reading}
        elif start and selection.state in {"waiting", "received"}:
            # Schedule under the authenticated context after committing the selection.
            check()
            self._loop.call_soon_threadsafe(self._schedule, owner, report, op)
        return {**reply, "refresh": result}

    def _read(self, owner: UUID, op: UUID) -> PriceRefreshRecord:
        with self._factory(owner) as uow:
            record = uow.price_refresh.read(op)
            uow.rollback()
        return record

    def _derive(
        self, owner: UUID, report: str, row: PriceRefreshRecord
    ) -> tuple[str, dict[str, object]]:
        view = self._strategy.read(owner, report, run_id=row.run_id)
        receipt = view.saved_receipt
        if (
            view.saved is None
            or receipt is None
            or receipt.owner_user_id != owner
            or receipt.report_id != report
            or receipt.run_id != row.run_id
            or receipt.artifact_sha256 != row.analysis_hash
            or hashlib.sha256(view.original).hexdigest() != row.base_hash
        ):
            raise MarketVersionUnavailable()
        return derive_price_view(view.saved, row, self._clock())

    def _schedule(self, owner: UUID, report: str, op: UUID) -> None:
        key = owner, op
        if self._closed or key in self._tasks:
            return
        self._tasks[key] = self._loop.create_task(self._run(owner, report, op))

    async def _run(self, owner: UUID, report: str, op: UUID) -> None:
        try:
            row = await self._executor.run(lambda: self._read(owner, op))
            if row.state == "waiting":
                await self._collect(owner, op, row)
            await self._executor.run(lambda: self._save_received(owner, report, op))
        except Exception as error:
            # A subsequent read uses the durable state; never infer a failed dispatch.
            _LOG.warning("Price update stopped (%s).", type(error).__name__)
        finally:
            self._tasks.pop((owner, op), None)

    async def _collect(self, owner: UUID, op: UUID, row: PriceRefreshRecord) -> None:
        turn = uuid4()
        remaining = (row.valid_until - self._clock()).total_seconds()
        deadline = self._loop.time() + min(
            remaining, SOURCE_WAIT_SECONDS + HISTORY_SECONDS
        )
        work = SourceWork(
            owner,
            turn,
            "itad",
            "price_refresh",
            deadline,
            HISTORY_SECONDS,
            operation=op,
        )

        def dispatch() -> bool:
            with self._factory(owner) as uow:
                changed = uow.price_refresh.command(op, "dispatch", turn=turn)
                uow.commit()
                return changed

        async def claim(request: HistoryRequest) -> None:
            if request != row.request:
                raise MarketVersionUnavailable()
            self._gate.require_dispatch(owner, "itad", requests=(turn,))
            if not await self._executor.run(dispatch):
                raise MarketVersionUnavailable()
            self._gate.require_dispatch(owner, "itad", requests=(turn,))

        async with self._gate.provider(work):
            result = await self._source(claim).acquire(row.request, row.use)

        def receive() -> None:
            with self._factory(owner) as uow:
                uow.price_refresh.command(op, "receive", turn=turn, snapshot=result)
                uow.commit()
            self._expiry_changed()

        await self._executor.run(receive)

    def _save_received(self, owner: UUID, report: str, op: UUID) -> None:
        row = self._read(owner, op)
        if row.state != "received":
            return
        digest, _ = self._derive(owner, report, row)
        with self._factory(owner) as uow:
            uow.price_refresh.command(op, "save", digest=digest)
            uow.commit()

    async def aclose(self) -> None:
        self._closed = True
        pending = list(self._tasks.values())
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
