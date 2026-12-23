"""One ITAD history collector and confirmation path for both protocols."""

from __future__ import annotations

from collections.abc import Callable

import httpx

from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.sources.itad_history import ItadHistorySource
from game_market_intel.sources.itad_history_contract import (
    HISTORY_BYTES,
    HISTORY_SECONDS,
    HistoryRequest,
    HistorySnapshot,
    HistoryUse,
)

from .experiment_acquisition import Acquisition
from .experiment_native import require_history
from .experiment_native_request import Route
from .experiment_supply import Permit
from .experiment_timing import outcome
from .experiment_transport import confirm_dispatch


async def collect_history(
    run: Acquisition,
    request: HistoryRequest,
    use: HistoryUse,
    check: Callable[[], None],
    end: float,
    *,
    route: Route | None = None,
) -> HistorySnapshot:
    if (route is None) != (run.worker.bridge.registration.continuation is None):
        raise JointStop("identity_conflict")
    slot = HISTORY if route else 41
    proof = (  # The caller checks authority before reserving or reading.
        route.proof(run.worker, slot, "itad", history=request)
        if route
        else request.sha256
    )

    def validate() -> None:
        check()
        if route is not None:
            require_history(
                request,
                use,
                run.worker.bridge.clock(),
                run.worker.bridge.registration.order.closes,
                run.resources.synthetic,
            )
            if route.proof(run.worker, slot, "itad", history=request) != proof:
                raise JointStop("identity_conflict")

    async def confirmed(value: HistorySnapshot | None) -> HistorySnapshot:
        stored = await run.confirm(slot, proof, HistorySnapshot, value, validate)
        if route is not None:
            validate()
            if stored.request != request or stored.use != use:
                raise JointStop("use_policy")
        return stored

    if run.steps.reuse(slot):
        return await confirmed(None)
    key = run.resources.itad_key
    if not key:
        raise JointStop("use_policy")
    gate = await run.reserve_turn(slot, proof, validate, end)
    permit: Permit | None = None
    started: float | None = None
    history_end: float

    async def before(value: HistoryRequest) -> None:
        nonlocal permit, started
        if value != request or permit is not None:
            raise JointStop("identity_conflict")
        validate()
        permit = await gate.issue("history", HISTORY_BYTES)
        validate()
        if route is not None:
            await confirm_dispatch(gate, history_end)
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
        nonlocal history_end
        validate()
        factory = run.resources.transport_factory
        transport = factory("itad") if factory else None
        if (use.synthetic and not isinstance(transport, httpx.MockTransport)) or (
            not use.synthetic and transport is not None
        ):
            raise JointStop("internal_contract")
        history_end = gate.timing.clock() + HISTORY_SECONDS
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
    return await confirmed(result)
