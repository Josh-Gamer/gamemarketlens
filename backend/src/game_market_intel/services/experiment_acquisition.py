"""Collect a single approved root in the order defined by its receipts.

The custodian supplies separately reviewed grants and evidence. Only exact
post-lookup references may be issued. A failed turn cannot be recreated
from a projection and no handler here can infer rights from an HTTP result.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from time import monotonic
from typing import Protocol
from uuid import UUID

from game_market_intel.identity.igdb import build_igdb_query
from game_market_intel.identity.models import IdentityCandidate, IdentityResolveData
from game_market_intel.identity.service import IdentityResolverService
from game_market_intel.identity.transport import HttpxIgdbIdentityTransport
from game_market_intel.research_reports.joint_contract import (
    ACQUISITION_SECONDS,
    JointIdentityManifest,
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_batch import Selection
from game_market_intel.research_reports.quality_pair.experiment_preparation import Root
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.quality_pair.experiment_target import (
    Intake,
    Lookup,
    SelectionProof,
    Target,
)
from game_market_intel.services.experiment_bridge import Worker
from game_market_intel.services.experiment_collection import capture
from game_market_intel.services.experiment_supply import Supply
from game_market_intel.services.experiment_transport import StudyTransport
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    Projection,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.sources.itad_prices import ItadPriceSource
from game_market_intel.sources.itad_projection import ItadSnapshot


class Custodian(Protocol):
    def check(self, lookup: Lookup, target: Target, at: datetime) -> None: ...

    def select(
        self, lookup: Lookup, target: Target, trace: Trace, found: IdentityResolveData
    ) -> tuple[SelectionProof, str]: ...

    def manifest(
        self,
        lookup: Lookup,
        candidate: IdentityCandidate,
        prices: ItadSnapshot,
        trace: Trace,
        proof: SelectionProof,
    ) -> tuple[JointIdentityManifest, str, dict[Stream, UUID]]: ...

    def seal(self, intake: Intake) -> str: ...


@dataclass(repr=False)
class Acquisition:
    worker: Worker
    head: str
    executor: ResearchReportSyncExecutor
    resources: JointCollectorResources
    custody: Custodian

    async def reserve_turn(
        self, first: int, proof: str, check: Callable[[], None], end: float
    ) -> Supply:
        check()
        self.worker = await self.executor.run(lambda: self.worker.renew(self.head))
        remaining = (
            self.worker.lease.until - self.worker.bridge.clock()
        ).total_seconds()
        return Supply(
            self.worker,
            self.head,
            proof,
            first,
            self.executor,
            min(end, monotonic() + remaining - 0.5),
        )

    async def turn[T](
        self,
        stream: Stream,
        first: int,
        proof: str,
        check: Callable[[], None],
        collect: Callable[[StudyTransport], Awaitable[T]],
        *,
        end: float,
        query: str | None = None,
        steam: int | None = None,
        scope: JointScope | None = None,
    ) -> T:
        gate = await self.reserve_turn(first, proof, check, end)
        resources = self.resources

        def validate() -> None:
            check()
            if scope is not None and scope.sha256 != proof:
                raise JointStop("identity_conflict")

        async def perform() -> T:
            validate()
            transport = StudyTransport(
                gate,
                stream,
                query=query,
                steam=steam,
                scope=scope,
                synthetic=resources.synthetic,
                check=validate,
                mock=resources.transport_factory(stream)
                if resources.transport_factory
                else None,
            )
            try:
                return await collect(transport)
            finally:
                await transport.close_owned()

        return await gate.run(perform)

    async def root(self, lookup: Lookup, prior: tuple[Selection, ...]) -> Root:
        w = self.worker
        ticket = w.ticket
        reg = w.bridge.registration
        order = reg.order
        index = ticket.lane - 1
        r = self.resources
        required: tuple[Stream, ...] = ("igdb", "steam_store", "steam_reviews", "itad")
        if (
            index != len(prior)
            or index >= len(reg.targets)
            or ticket.stopped is not None
            or self.head != ticket.binding
            or lookup.key != ticket.binding
            or self.worker.lease.head != self.head
            or ticket.deadline != lookup.closes
            or not set(required) <= set(r.configured_streams)
            or type(r.synthetic) is not bool
            or r.synthetic != (r.transport_factory is not None)
            or not r.igdb_credentials
            or not r.itad_key
        ):
            raise JointStop("identity_admission")
        target = reg.targets[index]
        if lookup != Lookup.start(
            order, target, prior, expected=reg.scope, owner=order.owner, at=ticket.opens
        ):
            raise JointStop("identity_conflict")
        clock = w.bridge.clock

        def check() -> None:
            now = clock()
            lookup.check(target, expected=ticket.binding, owner=order.owner, at=now)
            self.custody.check(lookup, target, now)

        check()
        if (await self.executor.run(w.trace)).receipts:
            raise JointStop("dispatch_unknown")
        credentials = r.igdb_credentials
        key = r.itad_key

        async def identify(transport: StudyTransport) -> IdentityResolveData:
            resolver = IdentityResolverService(
                HttpxIgdbIdentityTransport(transport=transport),
                credentials(),
                utc_clock=lambda: clock().timestamp(),
            )
            return (await resolver.resolve(target.request())).data

        end = monotonic() + ACQUISITION_SECONDS
        async with asyncio.timeout(ACQUISITION_SECONDS):
            found = await self.turn(
                "igdb",
                1,
                lookup.key,
                check,
                identify,
                end=end,
                query=build_igdb_query(target.request()),
            )
            first = await self.executor.run(self.worker.trace)
            decision, expected = self.custody.select(lookup, target, first, found)

            def choice() -> IdentityCandidate:
                check()
                return decision.confirm(
                    lookup,
                    target,
                    first,
                    found,
                    expected=expected,
                    approved_lookup=ticket.binding,
                    owner=order.owner,
                    at=clock(),
                )

            item = choice()

            def verified() -> None:
                if choice() != item:
                    raise JointStop("identity_conflict")

            async def quote(transport: StudyTransport) -> ItadSnapshot:
                return await ItadPriceSource(
                    key(), transport=transport, utc_clock=clock
                ).acquire(
                    igdb_id=item.source_game_id,
                    steam_app_id=target.steam,
                    title=item.canonical_title,
                    revision=1,
                )

            prices = await self.turn(
                "itad", 14, expected, verified, quote, end=end, steam=target.steam
            )
            trace = await self.executor.run(self.worker.trace)
            manifest, pin, grants = self.custody.manifest(
                lookup, item, prices, trace, decision
            )
            intake = Intake(
                target=target,
                lookup=lookup,
                decision=decision,
                found=found,
                manifest=manifest,
                approved_lookup=ticket.binding,
                approved_decision=expected,
                approved_manifest=pin,
                acquired=trace.key,
                price_projection=digest(prices.model_dump(mode="json")),
            )
            sealed = self.custody.seal(intake)
            selected = intake.select(
                trace, prices, expected=sealed, owner=order.owner, at=clock()
            )
            batch = lookup.bind(
                order,
                target,
                prior,
                selected,
                expected=ticket.binding,
                owner=order.owner,
                at=clock(),
            )
            scope = manifest.scope

            def approved() -> None:
                check()
                manifest.require_current(clock())
                if (
                    intake.key != sealed
                    or set(grants) != set(required)
                    or any(not g.int for g in grants.values())
                    or {u.stream for u in scope.use_versions} != set(required)
                    or any(
                        not (u.storage and u.display and u.export)
                        or u.retention_until is not None
                        and u.retention_until <= order.closes
                        for u in scope.use_versions
                    )
                ):
                    raise JointStop("use_policy")

            values: dict[Stream, Projection] = {"itad": prices}

            async def projection(transport: StudyTransport) -> Projection:
                return await r.collect(scope, stream, transport)

            for stream, slot in zip(required[:3], (5, 9, 10), strict=True):
                values[stream] = await self.turn(
                    stream,
                    slot,
                    selected.scope,
                    approved,
                    projection,
                    end=end,
                    scope=scope,
                )
            receipts = await self.executor.run(self.worker.trace)
            approved()
            data = capture(
                intake,
                batch,
                receipts,
                r,
                values,
                grants,
                expected_intake=sealed,
                expected_batch=batch.key,
                expected_trace=receipts.key,
                run=ticket.ticket,
                at=clock(),
            )
            return Root(
                intake=intake, selected=selected, trace=receipts, collection=data
            )
