"""Collect the strategic supplement once, using the same ticket and source ledger."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import timedelta
from hashlib import sha256
from time import monotonic
from typing import Protocol

import httpx

from game_market_intel.identity.transport import HttpxIgdbIdentityTransport
from game_market_intel.research_reports.competition_bundle import (
    CompetitionBundle,
    SubjectHistory,
)
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_batch import Selection
from game_market_intel.research_reports.quality_pair.experiment_fresh import (
    StrategyCustody,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Need,
    Root,
    Strategic,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    check_root,
    comparison_decisions,
)
from game_market_intel.research_reports.strategy_inputs import (
    StrategyRequest,
    StrategySelection,
    StrategySourceGrant,
    build_bundle,
)
from game_market_intel.services.experiment_acquisition import Acquisition
from game_market_intel.services.experiment_custody import Custodian
from game_market_intel.services.experiment_supply import Permit
from game_market_intel.services.experiment_timing import outcome
from game_market_intel.services.experiment_transport import StudyTransport
from game_market_intel.sources.competitive_snapshots import (
    CompetitiveProfileUse,
    RetainedCompetitiveProfile,
)
from game_market_intel.sources.igdb_competitive_profile import (
    CompetitiveIgdbProfile,
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceService
from game_market_intel.sources.itad_history import ItadHistorySource
from game_market_intel.sources.itad_history_contract import (
    HISTORY_BYTES,
    HistoryRequest,
    HistorySnapshot,
    HistoryUse,
)
from game_market_intel.sources.itad_projection import ItadBinding

from ..research_reports.quality_pair.experiment_release_consistency import (
    check_discovery,
)


class Rights(Protocol):
    """An independent custodian verifies the intersection for this exact sample."""

    def grants(self, root: Root) -> tuple[StrategySourceGrant, ...]: ...
    def profile(self, root: Root, number: int) -> CompetitiveProfileUse: ...
    def history(self, root: Root, request: HistoryRequest) -> HistoryUse: ...


async def _profile(
    run: Acquisition,
    use: CompetitiveProfileUse,
    first: int,
    check: Callable[[], None],
    end: float,
) -> RetainedCompetitiveProfile:
    credentials = run.resources.igdb_credentials
    if credentials is None:
        raise JointStop("use_policy")
    adapter = IgdbCompetitiveProfileAdapter()
    number = use.igdb_id
    clock = run.worker.bridge.clock

    async def acquire(transport: StudyTransport) -> RetainedCompetitiveProfile:
        check()
        service = IgdbGameProfileSourceService(
            HttpxIgdbIdentityTransport(transport=transport),
            credentials(),
            adapter=adapter,
            utc_clock=clock,
        )
        value = await service.acquire(number)
        if service.authentication_uncertain or not isinstance(
            value, CompetitiveIgdbProfile
        ):
            raise JointStop("dispatch_unknown")
        check()
        use.authorize(number, clock())
        return RetainedCompetitiveProfile.retain(value, use)

    return await run.turn(
        "igdb",
        first,
        digest(use.model_dump(mode="json")),
        check,
        acquire,
        expected=RetainedCompetitiveProfile,
        end=end,
        query=adapter.build_query(number),
    )


async def _history(
    run: Acquisition,
    request: HistoryRequest,
    use: HistoryUse,
    check: Callable[[], None],
    end: float,
) -> HistorySnapshot:
    if run.steps.reuse(41):
        return await run.confirm(41, request.sha256, HistorySnapshot, None, check)
    key = run.resources.itad_key
    if not key:
        raise JointStop("use_policy")
    gate = await run.reserve_turn(41, request.sha256, check, end)
    permit: Permit | None = None
    started: float | None = None

    async def before(value: HistoryRequest) -> None:
        nonlocal permit, started
        if value != request or permit is not None:
            raise JointStop("identity_conflict")
        check()
        permit = await gate.issue("history", HISTORY_BYTES)
        check()
        gate.require_dispatch()
        started = gate.timing.clock()

    async def after(status: int, size: int, complete: bool) -> None:
        nonlocal started
        if permit is None or started is None:
            raise JointStop("internal_contract")
        # Includes the collector's request preparation and response checks.
        gate.timing.append("history_span", started, "ok" if complete else "failed")
        started = None
        await gate.observe(permit, status, size, complete)

    async def collect() -> HistorySnapshot:
        check()
        factory = run.resources.transport_factory
        transport = factory("itad") if factory else None
        if (use.synthetic and not isinstance(transport, httpx.MockTransport)) or (
            not use.synthetic and transport is not None
        ):
            raise JointStop("internal_contract")
        try:
            return await ItadHistorySource(
                key(),
                before_dispatch=before,
                on_response=after,
                utc_clock=run.worker.bridge.clock,
                transport=transport,
            ).acquire(request, use)
        except BaseException as exc:
            if started is not None:
                gate.timing.append("history_span", started, outcome(exc))
            raise

    result = await gate.run(collect)
    return await run.confirm(41, request.sha256, HistorySnapshot, result, check)


async def compare(
    run: Acquisition,
    needed: Need,
    root: Root,
    prior: tuple[Selection, ...],
    rights: Rights,
) -> Strategic:
    """Accept a trusted reconstruction before draft generation."""
    w = run.worker
    ticket = w.ticket
    reg = w.bridge.registration
    order = reg.order
    clock = w.bridge.clock
    r = run.resources
    lookup = root.intake.lookup
    target = root.intake.target
    data = root.collection
    original = needed.source
    if (
        needed.kind != "strategy"
        or not isinstance(original, JointReportExport)
        or needed.head != run.head
        or run.head != w.lease.head
        or ticket.binding == run.head
        or ticket.stopped is not None
        or ticket.lane != len(prior) + 1
        or len(prior) >= len(reg.targets)
        or target != reg.targets[len(prior)]
        or (ticket.opens, ticket.deadline) != (lookup.opens, lookup.closes)
        or ticket.ticket != data.run
        or lookup.order != reg.scope
        or original.descriptor != data.descriptor
        or original.report.generated_at != data.generated
        or type(r.synthetic) is not bool
        or r.synthetic != (r.transport_factory is not None)
        or not {"igdb", "itad"} <= set(r.configured_streams)
        or not r.igdb_credentials
        or not r.itad_key
    ):
        raise JointStop("identity_conflict")

    def active() -> None:
        now = clock()
        lookup.check(target, expected=ticket.binding, owner=order.owner, at=now)
        run.custody.check(lookup, target, now)

    active()
    batch = lookup.bind(
        order,
        target,
        prior,
        root.selected,
        expected=ticket.binding,
        owner=order.owner,
        at=clock(),
    )
    check_root(
        batch,
        data,
        root.trace,
        expected_batch=batch.key,
        expected_collection=data.key,
        intake=root.intake,
        expected_intake=root.intake.key,
        at=clock(),
        synthetic=r.synthetic,
    )
    if (await run.executor.run(w.trace)) != root.trace:
        raise JointStop("dispatch_unknown")

    raw = original.model_dump_json().encode()
    identifier = original.report.report_id
    grants = rights.grants(root)
    maximum = batch.rules.maximum_comparisons
    live = {u.stream: u.version for u in data.descriptor.scope.use_versions}
    if (
        len(grants) != len(live)
        or {g.stream: g.original_use_version for g in grants} != live
        or any(
            g.synthetic is not r.synthetic
            or not (g.storage and g.display and g.export)
            or g.expires_at <= order.closes
            for g in grants
        )
    ):
        raise JointStop("use_policy")
    base = build_bundle(
        StrategyRequest(
            purpose="Evaluate positioning, evidence and testable opportunities.",
            platform="Windows",
            region="US",
            as_of=data.generated,
            recent_days=30,
            history_days=365,
            selections=(
                StrategySelection(
                    report_id=identifier,
                    original_sha256=sha256(raw).hexdigest(),
                    role="target",
                    selection_reason="Predeclared target with shared evidence.",
                ),
            ),
        ),
        {identifier: raw},
        grants,
        now=clock(),
    )

    prices = next(s.prices for s in data.sources if s.source.stream == "itad")
    if prices is None or not isinstance(prices.binding, ItadBinding):
        raise JointStop("identity_conflict")
    request = HistoryRequest(
        binding=prices.binding,
        window_start=data.generated - timedelta(days=365),
        window_end=data.generated,
    )
    history = rights.history(root, request)
    authorized: dict[int, CompetitiveProfileUse] = {}

    def check() -> None:
        active()
        if type(rights) is Custodian and rights is run.custody:
            current, prices_use, profiles = rights.comparison_rights(
                root, request, tuple(authorized)
            )
        else:
            current = rights.grants(root)
            prices_use = rights.history(root, request)
            profiles = tuple(rights.profile(root, n) for n in authorized)
        if current != grants or prices_use != history:
            raise JointStop("use_policy")
        history.authorize(request, clock())
        if not history.model_metrics:
            raise JointStop("use_policy")
        for (number, use), fresh in zip(authorized.items(), profiles, strict=True):
            if fresh != use or not use.model_text:
                raise JointStop("use_policy")
            use.authorize(number, clock())
        uses: tuple[CompetitiveProfileUse | HistoryUse, ...] = (
            *authorized.values(),
            history,
        )
        for row in uses:
            if (
                row.synthetic is not r.synthetic
                or not row.display
                or not row.export
                or row.expires_at <= order.closes
                or (
                    row.retention_until is not None
                    and row.retention_until <= order.closes
                )
            ):
                raise JointStop("use_policy")

    remaining = await run.start(strategy=True)
    end = monotonic() + remaining

    async def profile(number: int) -> RetainedCompetitiveProfile:
        if number in authorized or len(authorized) >= 1 + maximum:
            raise JointStop("identity_conflict")
        first = 17 + 4 * len(authorized)
        use = rights.profile(root, number)
        authorized[number] = use
        check()
        return await _profile(run, use, first, check, end)

    async with asyncio.timeout(remaining):
        discovery = await profile(root.selected.igdb)
        check_discovery(root.intake, data, discovery.content)
        candidates = discovery.content.candidates
        profiles = []
        for candidate in candidates[:maximum]:
            profiles.append(await profile(candidate.igdb_id))
        decisions = comparison_decisions(discovery, tuple(profiles), maximum)
        snapshot = await _history(run, request, history, check, end)
        check()
        limits = ["Profile similarity cannot prove competition or relative pricing."]
        if maximum < 5:
            limits.append(f"The approved comparison profile limit is {maximum}.")
        if sum(d.role is not None for d in decisions) < 5:
            limits.append("Fewer than five qualified comparisons were established.")
        trace = await run.executor.run(lambda: run.worker.trace(strategy=True))
        bundle = CompetitionBundle(
            base=base,
            collected_at=run.steps.finished(),
            discovery=discovery,
            decisions=decisions,
            profiles=tuple(profiles),
            histories=(
                SubjectHistory(
                    subject_id=base.scope.subjects[0].subject_id, snapshot=snapshot
                ),
            ),
            collection_limitations=tuple(limits),
        )
        result = Strategic(
            data=StrategyCustody(
                version="paired-strategy-v1",
                collection=data.key,
                proof=trace.key,
                at=run.steps.finished(),
                captured=bundle,
                grants=grants,
            ),
            trace=trace,
        )
        check()
        result.check(
            batch, root, original, clock(), order.closes, synthetic=r.synthetic
        )
        return result
