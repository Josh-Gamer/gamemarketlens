"""Run one native acquisition phase under the existing durable worker lease.

Use the sealed Steam order for a fresh target, then a separate history and
comparison phase. Cited roots can run only the latter. The caller supplies
independent authority and reads the sealed receipts again before publication.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from time import monotonic

from game_market_intel.research_reports.joint_contract import (
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.joint_projection import (
    JointCollected,
    project_joint_source,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_journal import Entry
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
    ROOT,
    WIDTH,
)
from game_market_intel.research_reports.root_publication_sources import (
    PublicationSource,
)
from game_market_intel.sources.itad_history_contract import (
    HistoryRequest,
    HistorySnapshot,
    HistoryUse,
)
from game_market_intel.sources.itad_prices import ItadPriceSource
from game_market_intel.sources.itad_projection import ItadSnapshot
from game_market_intel.sources.joint_native_bindings import NativePriceBinding

from .experiment_acquisition import Acquisition
from .experiment_bridge import Worker
from .experiment_collection import Projected
from .experiment_comparison_prefix import PaidComparison
from .experiment_history import collect_history
from .experiment_native import REQUIRED, STEAM, require_history, retained_history
from .experiment_native_request import Route
from .experiment_steps import Steps
from .experiment_transport import StudyTransport


@dataclass(frozen=True, repr=False)
class Material:
    store: JointCollected
    reviews: JointCollected
    captured: datetime


@dataclass(frozen=True, repr=False)
class SealedReader:
    """Rebuild an already committed phase, without transport or dispatch APIs."""

    worker: Worker
    route: Route
    mark: Entry
    tip: str
    until: datetime
    current: Callable[[Worker, str, Route, int, str], bool]

    @property
    def parent(self) -> str:
        return self.mark.prior

    @property
    def synthetic(self) -> bool:
        return self.worker.bridge.policy.synthetic

    def acquired_by(self) -> datetime:
        return self.mark.recorded

    def check(self, first: int, identity: str) -> None:
        w = self.worker
        self.mark.check()
        w.bridge.current()
        if (
            w.lease.head != self.tip
            or self.mark.ticket != w.ticket.ticket
            or self.mark.kind != ("strategy" if first >= HISTORY else "collection")
            or self.until > min(w.lease.until, w.ticket.deadline)
            or not w.ticket.opens <= self.mark.recorded <= w.bridge.clock() < self.until
            or self.current(w, self.parent, self.route, first, identity) is not True
        ):
            raise JointStop("use_policy")
        w.bridge.current()
        if not self.mark.recorded <= w.bridge.clock() < self.until:
            raise JointStop("deadline")


@dataclass(frozen=True, repr=False)
class PendingReader:
    """Replay a complete proposal before sealing. No transport, even on gaps."""

    worker: Worker
    route: Route
    parent: str
    until: datetime
    current: Callable[[Worker, str, Route, int, str], bool]
    prefix: PaidComparison | None = None

    @property
    def synthetic(self) -> bool:
        return self.worker.bridge.policy.synthetic

    def acquired_by(self) -> datetime:
        return self.worker.bridge.clock()

    def check(self, first: int, identity: str) -> None:
        w = self.worker
        w.bridge.current()
        if (
            self.parent != w.lease.head
            or not w.bridge.clock()
            < self.until
            <= min(w.lease.until, w.ticket.deadline)
            or self.current(w, self.parent, self.route, first, identity) is not True
        ):
            raise JointStop("use_policy")
        w.bridge.current()
        if w.bridge.clock() >= self.until:
            raise JointStop("deadline")

    def _restore[T: (HistorySnapshot, ItadSnapshot, Projected)](
        self, steps: Steps, first: int, key: str, proof: str, expected: type[T]
    ) -> T:
        if not steps.reuse(first):
            raise JointStop("dispatch_unknown")
        return steps.confirm(
            self.worker, first, proof, expected, None, lambda: self.check(first, key)
        )

    def _steam(self, steps: Steps, start: int, scope: JointScope) -> Material:
        rows = []
        for i, stream in enumerate(STEAM):
            first = start + i
            proof = self.route.proof(self.worker, first, stream, scope=scope)
            value = self._restore(steps, first, scope.sha256, proof, Projected)
            rows.append(_projected(value, scope, stream, self.worker, self.synthetic))
        if steps.last is None:
            raise JointStop("internal_contract")
        store, reviews = rows
        return _pair(store, reviews, steps.last)

    def root(self, scope: JointScope) -> tuple[Material, ItadSnapshot]:
        """A pending target may only be recovered from all three durable groups."""
        w = self.worker
        self.check(ROOT[0], scope.sha256)
        snap, app, _ = self.route.subject(w, ROOT[0])
        if snap.completed or snap.generated is not None:
            raise JointStop("identity_admission")
        slot = self.route.allocation.lanes[w.ticket.lane - 1].path[WIDTH]
        proof = self.route.proof(w, slot, "itad", steam=app)
        steps = Steps()
        steps.start(w, self.parent, strategy=False)
        pair = self._steam(steps, ROOT[0], scope)
        quote = self._restore(steps, slot, proof, proof, ItadSnapshot)
        _check_quote(self.route, app, quote)
        return replace(pair, captured=steps.finished()), quote

    def comparisons(
        self, request: HistoryRequest, use: HistoryUse, scopes: tuple[JointScope, ...]
    ) -> tuple[HistorySnapshot, tuple[Material, ...]]:
        w = self.worker
        identity = digest([request.sha256, use.model_dump(mode="json")])
        self.check(HISTORY, identity)
        require_history(
            request,
            use,
            w.bridge.clock(),
            w.bridge.registration.order.closes,
            self.synthetic,
        )
        steps = Steps()
        steps.start(w, self.parent, strategy=True)

        saved = _retained(w, self.prefix, request, use, scopes, self.synthetic)
        if saved is not None:
            previous, store = saved
            first, scope = HISTORY + 2, scopes[0]
            proof = self.route.proof(w, first, STEAM[1], scope=scope)
            row = self._restore(steps, first, scope.sha256, proof, Projected)
            reviews = _projected(row, scope, STEAM[1], w, self.synthetic)
            steps.finished()
            if steps.last is None:
                raise JointStop("internal_contract")
            return previous, (_pair(store, reviews, steps.last),)

        history = self._restore(
            steps,
            HISTORY,
            identity,
            self.route.proof(w, HISTORY, "itad", history=request),
            HistorySnapshot,
        )
        if history.request != request or history.use != use:
            raise JointStop("identity_conflict")
        pairs = tuple(
            self._steam(steps, HISTORY + 1 + n * WIDTH, scope)
            for n, scope in enumerate(scopes)
        )
        steps.finished()
        return history, pairs


def _retained(
    worker: Worker,
    prefix: PaidComparison | None,
    request: HistoryRequest,
    use: HistoryUse,
    scopes: tuple[JointScope, ...],
    synthetic: bool,
) -> tuple[HistorySnapshot, JointCollected] | None:
    """Only a verified prefix can replace the two original source turns."""
    reg = worker.bridge.registration
    pin = reg.comparison if worker.ticket.lane == 2 else None
    if pin is None and prefix is None:
        return None
    if (
        prefix is None
        or prefix.pin != pin
        or len(scopes) != 1
        or prefix.trace.key != prefix.pin.receipt
        or not isinstance(prefix.history.data, HistorySnapshot)
        or not isinstance(prefix.store.data, Projected)
        or prefix.history.data.request != request
    ):
        raise JointStop("identity_conflict")
    current = retained_history(
        prefix.history.data, use, worker.bridge.clock(), reg.order.closes, synthetic
    )
    return current, _projected(
        prefix.store.data, scopes[0], STEAM[0], worker, synthetic
    )


def inherited_comparison(
    reader: PendingReader | SealedReader,
    prefix: PaidComparison | None,
    request: HistoryRequest,
    use: HistoryUse,
    scopes: tuple[JointScope, ...],
) -> tuple[HistorySnapshot, tuple[Material, ...]]:
    """Verify a sealed group under the current grant without starting Steps."""
    w = reader.worker
    reader.check(HISTORY, digest([request.sha256, use.model_dump(mode="json")]))
    if (
        w.ticket.lane != 2
        or w.bridge.registration.dispatch_retry is None
        or prefix is None
        or prefix.reviews is None
        or not isinstance(prefix.reviews.data, Projected)
        or prefix.reviews.slot != HISTORY + 2
        or len(scopes) != 1
    ):
        raise JointStop("identity_conflict")
    saved = _retained(w, prefix, request, use, scopes, reader.synthetic)
    if saved is None:
        raise JointStop("identity_conflict")
    previous, store = saved
    scope = scopes[0]
    for i, stream in enumerate(STEAM, HISTORY + 1):
        reader.route.validate_target(w, i, stream, scope=scope)
        reader.check(i, scope.sha256)
    reviews = _projected(prefix.reviews.data, scope, STEAM[1], w, reader.synthetic)
    reader.check(HISTORY + 2, scope.sha256)
    return previous, (_pair(store, reviews, prefix.reviews.captured),)


def _check_quote(route: Route, app: int, prices: ItadSnapshot) -> None:
    if (
        not isinstance(prices.binding, NativePriceBinding)
        or prices.binding.steam_app_id != app
        or prices.binding.native_identity != "steam"
        or route.mapping is not None
        and prices.binding != route.mapping
    ):
        raise JointStop("identity_conflict")


def _projected(
    projected: Projected,
    scope: JointScope,
    stream: Stream,
    worker: Worker,
    synthetic: bool,
) -> JointCollected:
    row = projected.row
    PublicationSource.capture(row).require_binding(
        scope, worker.bridge.registration.order.closes, synthetic
    )
    if (
        projected.igdb is not None
        or projected.steam is not None
        or row.source.stream != stream
        or row.official_site_record is not None
        or not row.has_substantive_evidence
    ):
        raise JointStop("identity_conflict")
    return row


def _pair(store: JointCollected, reviews: JointCollected, at: datetime) -> Material:
    if reviews.received is None or reviews.excluded is None:
        raise JointStop("internal_contract")
    return Material(store, reviews, at)


@dataclass(frozen=True, repr=False)
class Reader:
    run: Acquisition
    route: Route
    # The custodian verifies the exact source scope and independent pins
    # against the current ticket, terms, worker fence and grant on each use.
    current: Callable[[Worker, str, Route, int, str], bool]
    prefix: PaidComparison | None = None

    @property
    def worker(self) -> Worker:
        return self.run.worker

    @property
    def parent(self) -> str:
        return self.run.head

    @property
    def synthetic(self) -> bool:
        return self.run.resources.synthetic

    def acquired_by(self) -> datetime:
        return self.worker.bridge.clock()

    def check(self, first: int, identity: str) -> None:
        w = self.run.worker
        r = self.run.resources
        if (
            w.lease.head != self.run.head
            or not set(REQUIRED) <= set(r.configured_streams)
            or r.igdb_credentials is not None
            or type(r.synthetic) is not bool
            or r.synthetic != (r.transport_factory is not None)
            or not r.itad_key
            or self.current(w, self.run.head, self.route, first, identity) is not True
        ):
            raise JointStop("use_policy")

    async def _read(
        self, scope: JointScope, stream: Stream, first: int, end: float
    ) -> JointCollected:
        run = self.run

        def approved() -> None:
            self.check(first, scope.sha256)

        approved()
        proof = self.route.proof(run.worker, first, stream, scope=scope)
        use = next(u for u in scope.use_versions if u.stream == stream)

        async def project(transport: StudyTransport) -> Projected:
            raw = await run.resources.collect(scope, stream, transport)
            approved()
            row = project_joint_source(
                scope, stream, raw, use, synthetic=run.resources.synthetic
            )
            return Projected(replace(row, official_site_record=None), None, None)

        projected = await run.turn(
            stream,
            first,
            proof,
            approved,
            project,
            expected=Projected,
            end=end,
            scope=scope,
            route=self.route,
        )
        return _projected(projected, scope, stream, self.worker, self.synthetic)

    async def _pair(self, scope: JointScope, first: int, end: float) -> Material:
        store = await self._read(scope, STEAM[0], first, end)
        reviews = await self._read(scope, STEAM[1], first + 1, end)
        captured = self.run.steps.last
        if captured is None:
            raise JointStop("internal_contract")
        return _pair(store, reviews, captured)

    async def root(self, scope: JointScope) -> tuple[Material, ItadSnapshot]:
        run = self.run
        first = ROOT[0]
        self.check(first, scope.sha256)
        self.route.proof(run.worker, first, STEAM[0], scope=scope)
        snap, app, title = self.route.subject(run.worker, first)
        key = run.resources.itad_key
        if snap.completed or snap.generated is not None or key is None:
            raise JointStop("identity_admission")
        price_slot = self.route.allocation.lanes[run.worker.ticket.lane - 1].path[WIDTH]
        proof = self.route.proof(run.worker, price_slot, "itad", steam=app)

        def approved() -> None:
            self.check(price_slot, proof)

        async def quote(transport: StudyTransport) -> ItadSnapshot:
            continuation = run.worker.bridge.registration.continuation
            managed = continuation is not None and continuation.lookup_retry is not None
            return await ItadPriceSource(
                key(),
                transport=transport,
                utc_clock=run.worker.bridge.clock,
                before_stage=transport.prepare_price if managed else None,
            ).acquire(
                igdb_id=None,
                steam_app_id=app,
                title=title,
                revision=1,
                expected_itad_id=self.route.mapping.itad_id
                if self.route.mapping
                else None,
            )

        remaining = await run.start(strategy=False)
        end = monotonic() + remaining
        async with asyncio.timeout(remaining):
            pair = await self._pair(scope, first, end)
            prices = await run.turn(
                "itad",
                price_slot,
                proof,
                approved,
                quote,
                expected=ItadSnapshot,
                end=end,
                steam=app,
                route=self.route,
            )
            _check_quote(self.route, app, prices)
            return replace(pair, captured=run.steps.finished()), prices

    async def comparisons(
        self, request: HistoryRequest, use: HistoryUse, scopes: tuple[JointScope, ...]
    ) -> tuple[HistorySnapshot, tuple[Material, ...]]:
        run = self.run

        # The reviewer binds the grant as well as the exact price request.
        def approved() -> None:
            self.check(HISTORY, digest([request.sha256, use.model_dump(mode="json")]))
            require_history(
                request,
                use,
                run.worker.bridge.clock(),
                run.worker.bridge.registration.order.closes,
                run.resources.synthetic,
            )

        approved()
        self.route.proof(run.worker, HISTORY, "itad", history=request)
        lane = self.route.allocation.lanes[run.worker.ticket.lane - 1]
        if len(scopes) != lane.references or use.synthetic != run.resources.synthetic:
            raise JointStop("use_policy")
        # Check the whole frozen selection before spending the history call.
        starts = tuple(HISTORY + 1 + i * WIDTH for i in range(len(scopes)))
        for first, scope in zip(starts, scopes, strict=True):
            self.check(first, scope.sha256)
            self.route.proof(run.worker, first, STEAM[0], scope=scope)

        saved = _retained(run.worker, self.prefix, request, use, scopes, self.synthetic)
        remaining = await run.start(strategy=True)
        end = monotonic() + remaining
        async with asyncio.timeout(remaining):
            if saved is not None:
                previous, store = saved
                reviews = await self._read(scopes[0], STEAM[1], HISTORY + 2, end)
                run.steps.finished()
                if run.steps.last is None:
                    raise JointStop("internal_contract")
                return previous, (_pair(store, reviews, run.steps.last),)
            history = await collect_history(
                run, request, use, approved, end, route=self.route
            )
            if history.request != request or not history.observations:
                raise JointStop("identity_conflict")
            pairs = []
            for first, scope in zip(starts, scopes, strict=True):
                pairs.append(await self._pair(scope, first, end))
            run.steps.finished()
            return history, tuple(pairs)
